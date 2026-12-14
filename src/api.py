"""Flask JSON API."""

from pathlib import Path
from typing import Optional

from flask import Flask, jsonify, request

from .database import Database
from .service import TicketService
from .workflow import ConflictError, DomainError, NotFoundError, ValidationError


def create_app(db_path: Optional[Path] = None) -> Flask:
    app = Flask(__name__)
    database = Database(db_path or Path(__file__).resolve().parent.parent / "maintenance.db")
    database.initialize()
    service = TicketService(database)

    @app.errorhandler(ValidationError)
    def handle_validation(error):
        return jsonify({"error": "validation_error", "message": str(error)}), 400

    @app.errorhandler(NotFoundError)
    def handle_not_found(error):
        return jsonify({"error": "not_found", "message": str(error)}), 404

    @app.errorhandler(ConflictError)
    def handle_conflict(error):
        return jsonify({"error": "conflict", "message": str(error)}), 409

    @app.errorhandler(DomainError)
    def handle_domain(error):
        return jsonify({"error": "domain_error", "message": str(error)}), 400

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    @app.post("/tickets")
    def create_ticket():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "validation_error", "message": "JSON body is required"}), 400
        required = ("asset_id", "title", "description", "category")
        missing = [key for key in required if key not in data]
        if missing:
            return jsonify({
                "error": "validation_error",
                "message": f"Missing fields: {', '.join(missing)}",
            }), 400
        if not isinstance(data["asset_id"], int):
            return jsonify({"error": "validation_error", "message": "asset_id must be an integer"}), 400
        ticket = service.create_ticket(
            asset_id=data["asset_id"],
            title=data["title"],
            description=data["description"],
            category=data["category"],
        )
        return jsonify(ticket), 201

    @app.get("/tickets")
    def list_tickets():
        status = request.args.get("status")
        return jsonify({"tickets": service.list_tickets(status)})

    @app.get("/tickets/<int:ticket_id>")
    def get_ticket(ticket_id):
        ticket = service.get_ticket(ticket_id)
        history = service.get_history(ticket_id)
        payload = dict(ticket)
        payload["history"] = history
        return jsonify(payload)

    @app.post("/tickets/<int:ticket_id>/status")
    def transition_ticket(ticket_id):
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or "status" not in data:
            return jsonify({
                "error": "validation_error",
                "message": "JSON body with status is required",
            }), 400
        ticket = service.transition_ticket(
            ticket_id=ticket_id,
            target_status=data["status"],
            technician_id=data.get("technician_id"),
            note=data.get("note"),
            resolution=data.get("resolution"),
        )
        return jsonify(ticket)

    @app.get("/reports/sla-breaches")
    def sla_breaches():
        try:
            at_risk_hours = int(request.args.get("at_risk_hours", "24"))
        except ValueError:
            raise ValidationError("at_risk_hours must be an integer")
        return jsonify({
            "at_risk_hours": at_risk_hours,
            "tickets": service.sla_breaches(at_risk_hours),
        })

    return app
