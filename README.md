# Smart Maintenance Ticket Management System

A $0-cost, local portfolio project for Software Engineer roles. It demonstrates a typed Python domain model, Flask REST API, normalized SQLite persistence, transactional audit history, deterministic business rules, SQL reporting, and command-line operations.

This project contains no AI/ML, NLP, embeddings, or generative-AI components.

## Architecture

- **`src/models.py`** - Enums and dataclasses for assets, technicians, tickets, and history.
- **`src/workflow.py`** - State-machine transitions, priority scoring, SLA deadlines, and domain exceptions.
- **`src/database.py`** - SQLite connection management, schema initialization, seed data, and repository queries.
- **`src/service.py`** - Use-case orchestration and cross-record validation.
- **`src/api.py`** - Flask routes and JSON/error responses.
- **`src/cli.py`** - Seed, create, list, transition, SLA, and server commands.
- **`sql/`** - Schema, constraints, indexes, seed support, and reporting queries.

Every ticket and status change is committed with its matching history row in the same SQLite transaction.

## State Machine

```text
OPEN -> ASSIGNED -> IN_PROGRESS -> CLOSED
  \      |             \
   \     +-> ON_HOLD    +-> ON_HOLD
    +----> ON_HOLD

CLOSED -> OPEN
```

Rules:

- `OPEN -> CLOSED` is invalid.
- `ASSIGNED` requires an active technician.
- `CLOSED` requires a resolution.
- A closed ticket must be reopened before other status changes.
- Invalid transitions return HTTP `409`; missing records return `404`; bad input returns `400`.

## Deterministic Priority and SLA Rules

Priority points combine criticality and category:

| Criticality | Points | Category | Points |
|---|---:|---|---:|
| LOW | 0 | MECHANICAL | 1 |
| MEDIUM | 1 | HVAC | 1 |
| HIGH | 2 | PLUMBING | 1 |
| CRITICAL | 3 | ELECTRICAL | 2 |
|  |  | SAFETY | 3 |

The combined score is mapped to `URGENT` (5+), `HIGH` (3-4), `MEDIUM` (1-2), or `LOW` (0). SLA targets are 4, 24, 72, and 168 hours respectively.

Open tickets after the target are `BREACHED`; open tickets due within the at-risk window are `AT_RISK`.

## Windows Command Prompt Setup

From the project directory:

```bat
cd smart-maintenance-ticket-system
py -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m src.cli seed
python -m pytest -q
python -m src.cli serve
```

The default database is `maintenance.db` beside the project. A custom path is accepted by every CLI command, for example:

```bat
python -m src.cli --db C:\temp\maintenance.db seed
```

All filesystem operations use `pathlib.Path`.

## CLI Examples

```bat
python -m src.cli seed
python -m src.cli create --asset-id 1 --title "Pump leak" --description "Visible coolant leak" --category MECHANICAL
python -m src.cli list
python -m src.cli list --status OPEN
python -m src.cli transition 1 ASSIGNED --technician-id 1 --note "Assigned to technician"
python -m src.cli transition 1 IN_PROGRESS --note "Work started"
python -m src.cli transition 1 CLOSED --resolution "Seal replaced and tested"
python -m src.cli sla-check --at-risk-hours 24
python -m src.cli serve --host 127.0.0.1 --port 5000
```

## API Examples

Health check:

```bat
curl http://127.0.0.1:5000/health
```

Create a ticket:

```bat
curl -X POST http://127.0.0.1:5000/tickets -H "Content-Type: application/json" -d "{\"asset_id\":1,\"title\":\"Pump leak\",\"description\":\"Visible coolant leak\",\"category\":\"MECHANICAL\"}"
```

Assign and complete:

```bat
curl -X POST http://127.0.0.1:5000/tickets/1/status -H "Content-Type: application/json" -d "{\"status\":\"ASSIGNED\",\"technician_id\":1,\"note\":\"Assigned\"}"
curl -X POST http://127.0.0.1:5000/tickets/1/status -H "Content-Type: application/json" -d "{\"status\":\"IN_PROGRESS\",\"note\":\"Work started\"}"
curl -X POST http://127.0.0.1:5000/tickets/1/status -H "Content-Type: application/json" -d "{\"status\":\"CLOSED\",\"resolution\":\"Seal replaced\"}"
```

Other endpoints:

- `GET /tickets?status=OPEN`
- `GET /tickets/<id>`
- `GET /reports/sla-breaches?at_risk_hours=24`

## Testing

```bat
python -m pytest -q
```

The unit tests cover transitions, priority, and SLA calculations. Integration tests use temporary SQLite databases and Flask's test client to verify persistence, audit history, validation, and API status codes.

## SQL Reports

`sql/02_reports.sql` contains open backlog, SLA breach/at-risk, technician workload, and repeat-asset incident queries. Run them with SQLite-compatible tooling or adapt named parameters for `:now_iso` and `:at_risk_hours`.

## Future Improvements

- Authentication and role-based authorization
- Paginated list endpoints and filtering
- Migrations and a production database
- Deployment to a free-tier application host
- Notification adapters for email or team chat
