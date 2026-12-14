from pathlib import Path

import pytest

from src.api import create_app
from src.database import Database
from src.service import TicketService
from src.workflow import ConflictError, ValidationError


@pytest.fixture
def database(tmp_path: Path) -> Database:
    db = Database(tmp_path / "test.db")
    db.initialize()
    db.add_asset("PUMP-TEST", "Test Pump", "Test Lab", "HIGH")
    with db.connect() as connection:
        connection.execute(
            "INSERT INTO technicians (name,specialization) VALUES (?,?)",
            ("Test Tech", "Mechanical"),
        )
    return db


def test_service_persists_ticket_and_audit_history(database):
    service = TicketService(database)
    ticket = service.create_ticket(
        1, "Seal leak", "Visible seal leak", "MECHANICAL"
    )
    assert ticket["status"] == "OPEN"
    history = service.get_history(ticket["id"])
    assert history[0]["from_status"] == "OPEN"
    assert history[0]["to_status"] == "OPEN"

    assigned = service.transition_ticket(
        ticket["id"], "ASSIGNED", technician_id=1, note="Assigned"
    )
    assert assigned["technician_id"] == 1
    history = service.get_history(ticket["id"])
    assert [item["to_status"] for item in history] == ["OPEN", "ASSIGNED"]


def test_closed_ticket_must_be_reopened(database):
    service = TicketService(database)
    ticket = service.create_ticket(1, "Safety issue", "Guard missing", "SAFETY")
    service.transition_ticket(
        ticket["id"], "ASSIGNED", technician_id=1
    )
    service.transition_ticket(ticket["id"], "IN_PROGRESS")
    service.transition_ticket(
        ticket["id"], "CLOSED", resolution="Guard replaced"
    )

    with pytest.raises(ConflictError):
        service.transition_ticket(ticket["id"], "IN_PROGRESS")

    reopened = service.transition_ticket(ticket["id"], "OPEN", note="Reopened")
    assert reopened["status"] == "OPEN"


def test_api_health_create_status_and_sla(database, tmp_path):
    app = create_app(database.db_path)
    app.config.update(TESTING=True)
    client = app.test_client()

    assert client.get("/health").get_json()["status"] == "ok"

    created = client.post("/tickets", json={
        "asset_id": 1,
        "title": "Fan noise",
        "description": "Unusual bearing noise",
        "category": "MECHANICAL",
    })
    assert created.status_code == 201
    ticket_id = created.get_json()["id"]

    invalid = client.post(
        f"/tickets/{ticket_id}/status",
        json={"status": "CLOSED", "resolution": "No work"},
    )
    assert invalid.status_code == 409

    assigned = client.post(
        f"/tickets/{ticket_id}/status",
        json={"status": "ASSIGNED", "technician_id": 1},
    )
    assert assigned.status_code == 200

    detail = client.get(f"/tickets/{ticket_id}")
    assert detail.status_code == 200
    assert len(detail.get_json()["history"]) == 2

    report = client.get("/reports/sla-breaches")
    assert report.status_code == 200
