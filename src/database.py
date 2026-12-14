"""SQLite connection and repository implementation."""

import sqlite3
from pathlib import Path
from typing import Iterable, Optional

from .models import (
    Asset,
    Category,
    Criticality,
    Priority,
    StatusHistory,
    Technician,
    Ticket,
    TicketStatus,
    parse_datetime,
)


class Database:
    """Owns SQLite connections and normalized ticket persistence."""

    def __init__(self, db_path: Path, schema_path: Optional[Path] = None):
        self.db_path = Path(db_path)
        self.schema_path = schema_path or (
            Path(__file__).resolve().parent.parent / "sql" / "01_schema.sql"
        )

    def connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(self.db_path), timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(self.schema_path.read_text(encoding="utf-8"))

    def seed(self) -> None:
        now = "2026-01-01T08:00:00Z"
        with self.connect() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO assets (asset_tag,name,location,criticality) "
                "VALUES (?,?,?,?)",
                ("PUMP-001", "Chiller Water Pump", "Plant Room A", "HIGH"),
            )
            connection.execute(
                "INSERT OR IGNORE INTO assets (asset_tag,name,location,criticality) "
                "VALUES (?,?,?,?)",
                ("AHU-014", "Air Handling Unit", "Office Wing", "MEDIUM"),
            )
            connection.execute(
                "INSERT OR IGNORE INTO technicians (name,specialization) "
                "VALUES (?,?)",
                ("Jordan Lee", "HVAC"),
            )
            pump = connection.execute(
                "SELECT id FROM assets WHERE asset_tag='PUMP-001'"
            ).fetchone()
            ahu = connection.execute(
                "SELECT id FROM assets WHERE asset_tag='AHU-014'"
            ).fetchone()
            tech = connection.execute(
                "SELECT id FROM technicians WHERE name='Jordan Lee'"
            ).fetchone()
            if pump and ahu and tech:
                exists = connection.execute(
                    "SELECT id FROM maintenance_tickets "
                    "WHERE title='Water pump vibration'"
                ).fetchone()
                if exists is None:
                    cursor = connection.execute(
                        """INSERT INTO maintenance_tickets
                           (asset_id,technician_id,title,description,category,priority,
                            status,created_at,updated_at,sla_target_at)
                           VALUES (?,?,?,?,?,?,?,?,?,?)""",
                        (pump["id"], tech["id"], "Water pump vibration",
                         "High vibration detected during inspection", "MECHANICAL",
                         "HIGH", "ASSIGNED", now, now, "2026-01-02T08:00:00Z"),
                    )
                    connection.execute(
                        """INSERT INTO ticket_status_history
                           (ticket_id,from_status,to_status,changed_at,note)
                           VALUES (?,?,?,?,?)""",
                        (cursor.lastrowid, "NEW", "OPEN", now, "Ticket created"),
                    )
                    connection.execute(
                        """INSERT INTO ticket_status_history
                           (ticket_id,from_status,to_status,changed_at,note)
                           VALUES (?,?,?,?,?)""",
                        (cursor.lastrowid, "OPEN", "ASSIGNED", now, "Seed assignment"),
                    )

    def add_asset(self, asset_tag: str, name: str, location: str,
                  criticality: str) -> Asset:
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO assets (asset_tag,name,location,criticality) "
                "VALUES (?,?,?,?)",
                (asset_tag, name, location, criticality),
            )
            row = connection.execute(
                "SELECT * FROM assets WHERE id=?", (cursor.lastrowid,)
            ).fetchone()
        return self._asset_from_row(row)

    def get_asset(self, asset_id: int) -> Optional[Asset]:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM assets WHERE id=?", (asset_id,)
            ).fetchone()
        return self._asset_from_row(row) if row else None

    def list_assets(self) -> list[Asset]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM assets ORDER BY asset_tag"
            ).fetchall()
        return [self._asset_from_row(row) for row in rows]

    def list_technicians(self) -> list[Technician]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM technicians WHERE active=1 ORDER BY name"
            ).fetchall()
        return [self._technician_from_row(row) for row in rows]

    def get_technician(self, technician_id: int) -> Optional[Technician]:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM technicians WHERE id=?", (technician_id,)
            ).fetchone()
        return self._technician_from_row(row) if row else None

    def create_ticket(self, asset_id: int, title: str, description: str,
                      category: Category, priority: Priority,
                      created_at: str, sla_target_at: str) -> Ticket:
        with self.connect() as connection:
            cursor = connection.execute(
                """INSERT INTO maintenance_tickets
                   (asset_id, title, description, category, priority, status,
                    created_at, updated_at, sla_target_at)
                   VALUES (?, ?, ?, ?, ?, 'OPEN', ?, ?, ?)""",
                (asset_id, title, description, category.value, priority.value,
                 created_at, created_at, sla_target_at),
            )
            ticket_id = cursor.lastrowid
            connection.execute(
                """INSERT INTO ticket_status_history
                   (ticket_id, from_status, to_status, changed_at, note)
                   VALUES (?, 'NEW', 'OPEN', ?, ?)""",
                (ticket_id, created_at, "Ticket created"),
            )
            row = connection.execute(
                "SELECT * FROM maintenance_tickets WHERE id=?", (ticket_id,)
            ).fetchone()
        return self._ticket_from_row(row)

    def get_ticket(self, ticket_id: int) -> Optional[Ticket]:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM maintenance_tickets WHERE id=?", (ticket_id,)
            ).fetchone()
        return self._ticket_from_row(row) if row else None

    def list_tickets(self, status: Optional[str] = None) -> list[Ticket]:
        query = "SELECT * FROM maintenance_tickets"
        params: tuple = ()
        if status:
            query += " WHERE status=?"
            params = (status,)
        query += " ORDER BY sla_target_at, id"
        with self.connect() as connection:
            rows = connection.execute(query, params).fetchall()
        return [self._ticket_from_row(row) for row in rows]

    def transition_ticket(self, ticket_id: int, target_status: TicketStatus,
                          technician_id: Optional[int], changed_at: str,
                          note: Optional[str], resolution: Optional[str]) -> Ticket:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM maintenance_tickets WHERE id=?", (ticket_id,)
            ).fetchone()
            if not row:
                raise LookupError("Ticket not found")
            current = TicketStatus(row["status"])

            closed_at = changed_at if target_status == TicketStatus.CLOSED else None
            if target_status == TicketStatus.OPEN:
                closed_at = None
                resolution = None

            assignments = ""
            params: list = [target_status.value, changed_at]
            if technician_id is not None:
                assignments += ", technician_id=?"
                params.append(technician_id)
            assignments += ", closed_at=?"
            params.append(closed_at)
            if target_status == TicketStatus.OPEN:
                assignments += ", resolution=NULL"
            elif resolution is not None:
                assignments += ", resolution=?"
                params.append(resolution)
            params.extend([ticket_id])

            connection.execute(
                "UPDATE maintenance_tickets SET status=?, updated_at=?"
                + assignments
                + " WHERE id=?",
                tuple(params),
            )
            connection.execute(
                """INSERT INTO ticket_status_history
                   (ticket_id, from_status, to_status, changed_at, note)
                   VALUES (?, ?, ?, ?, ?)""",
                (ticket_id, current.value, target_status.value, changed_at, note),
            )
            updated = connection.execute(
                "SELECT * FROM maintenance_tickets WHERE id=?", (ticket_id,)
            ).fetchone()
        return self._ticket_from_row(updated)

    def get_history(self, ticket_id: int) -> list[StatusHistory]:
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT * FROM ticket_status_history
                   WHERE ticket_id=? ORDER BY changed_at, id""",
                (ticket_id,),
            ).fetchall()
        history = []
        for row in rows:
            history.append(StatusHistory(
                id=row["id"],
                ticket_id=row["ticket_id"],
                from_status=(TicketStatus.OPEN if row["from_status"] == "NEW"
                             else TicketStatus(row["from_status"])),
                to_status=TicketStatus(row["to_status"]),
                changed_at=parse_datetime(row["changed_at"]),
                note=row["note"],
            ))
        return history

    def sla_report(self, now: str, at_risk_hours: int = 24) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT t.id, t.title, t.status, t.priority, t.sla_target_at
                   FROM maintenance_tickets t
                   WHERE t.status <> 'CLOSED'
                     AND t.sla_target_at <= datetime(?, '+' || ? || ' hours')
                   ORDER BY t.sla_target_at""",
                (now, at_risk_hours),
            ).fetchall()
        result = []
        for row in rows:
            target = parse_datetime(row["sla_target_at"])
            state = "BREACHED" if target < parse_datetime(now) else "AT_RISK"
            result.append({
                "id": row["id"],
                "title": row["title"],
                "status": row["status"],
                "priority": row["priority"],
                "sla_target_at": row["sla_target_at"],
                "sla_state": state,
            })
        return result

    def open_backlog(self) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT t.id,t.title,t.status,t.priority,t.category,
                          a.asset_tag,a.name AS asset_name,a.location,
                          COALESCE(te.name,'Unassigned') AS technician,
                          t.created_at,t.sla_target_at
                   FROM maintenance_tickets t
                   JOIN assets a ON a.id=t.asset_id
                   LEFT JOIN technicians te ON te.id=t.technician_id
                   WHERE t.status <> 'CLOSED'
                   ORDER BY CASE t.priority WHEN 'URGENT' THEN 1
                            WHEN 'HIGH' THEN 2 WHEN 'MEDIUM' THEN 3 ELSE 4 END,
                            t.sla_target_at"""
            ).fetchall()
        return [dict(row) for row in rows]

    def workload_report(self) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT te.id,te.name,te.specialization,
                          COUNT(CASE WHEN t.status <> 'CLOSED' THEN 1 END) AS open_tickets
                   FROM technicians te
                   LEFT JOIN maintenance_tickets t ON t.technician_id=te.id
                   WHERE te.active=1
                   GROUP BY te.id,te.name,te.specialization
                   ORDER BY open_tickets DESC,te.name"""
            ).fetchall()
        return [dict(row) for row in rows]

    def repeat_asset_report(self) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                """SELECT a.id,a.asset_tag,a.name,COUNT(*) AS incident_count,
                          MIN(t.created_at) AS first_incident,
                          MAX(t.created_at) AS latest_incident
                   FROM maintenance_tickets t
                   JOIN assets a ON a.id=t.asset_id
                   GROUP BY a.id,a.asset_tag,a.name
                   HAVING COUNT(*) >= 2
                   ORDER BY incident_count DESC,latest_incident DESC"""
            ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def _asset_from_row(row: sqlite3.Row) -> Asset:
        return Asset(
            id=row["id"], asset_tag=row["asset_tag"], name=row["name"],
            location=row["location"], criticality=Criticality(row["criticality"]),
            active=bool(row["active"]),
        )

    @staticmethod
    def _technician_from_row(row: sqlite3.Row) -> Technician:
        return Technician(
            id=row["id"], name=row["name"], specialization=row["specialization"],
            active=bool(row["active"]),
        )

    @staticmethod
    def _ticket_from_row(row: sqlite3.Row) -> Ticket:
        return Ticket(
            id=row["id"], asset_id=row["asset_id"],
            technician_id=row["technician_id"], title=row["title"],
            description=row["description"], category=Category(row["category"]),
            priority=Priority(row["priority"]), status=TicketStatus(row["status"]),
            created_at=parse_datetime(row["created_at"]),
            updated_at=parse_datetime(row["updated_at"]),
            sla_target_at=parse_datetime(row["sla_target_at"]),
            closed_at=(parse_datetime(row["closed_at"]) if row["closed_at"] else None),
            resolution=row["resolution"],
        )
