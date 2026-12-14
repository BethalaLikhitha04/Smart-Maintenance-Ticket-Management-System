"""Command-line interface for local operations on Windows and Unix."""

import argparse
import json
from pathlib import Path

from .api import create_app
from .database import Database
from .service import TicketService


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = PROJECT_ROOT / "maintenance.db"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Smart Maintenance Ticket Management System",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help="SQLite database path",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("seed", help="Initialize schema and load sample data")

    create = subparsers.add_parser("create", help="Create a ticket")
    create.add_argument("--asset-id", type=int, required=True)
    create.add_argument("--title", required=True)
    create.add_argument("--description", required=True)
    create.add_argument("--category", required=True)

    listing = subparsers.add_parser("list", help="List tickets")
    listing.add_argument("--status")

    transition = subparsers.add_parser("transition", help="Change ticket status")
    transition.add_argument("ticket_id", type=int)
    transition.add_argument("status")
    transition.add_argument("--technician-id", type=int)
    transition.add_argument("--note")
    transition.add_argument("--resolution")

    sla = subparsers.add_parser("sla-check", help="List breached or at-risk tickets")
    sla.add_argument("--at-risk-hours", type=int, default=24)

    serve = subparsers.add_parser("serve", help="Run the Flask development server")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=5000)
    serve.add_argument("--debug", action="store_true")
    return parser


def print_json(value) -> None:
    print(json.dumps(value, indent=2))


def main() -> None:
    args = build_parser().parse_args()
    database = Database(args.db)
    database.initialize()
    service = TicketService(database)

    if args.command == "seed":
        database.seed()
        print_json({"seeded": True, "database": str(args.db)})
    elif args.command == "create":
        print_json(service.create_ticket(
            args.asset_id, args.title, args.description, args.category
        ))
    elif args.command == "list":
        print_json({"tickets": service.list_tickets(args.status)})
    elif args.command == "transition":
        print_json(service.transition_ticket(
            args.ticket_id,
            args.status,
            technician_id=args.technician_id,
            note=args.note,
            resolution=args.resolution,
        ))
    elif args.command == "sla-check":
        print_json({"tickets": service.sla_breaches(args.at_risk_hours)})
    elif args.command == "serve":
        app = create_app(args.db)
        app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
