PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_tag TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    location TEXT NOT NULL,
    criticality TEXT NOT NULL CHECK (criticality IN ('LOW','MEDIUM','HIGH','CRITICAL')),
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1))
);

CREATE TABLE IF NOT EXISTS technicians (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    specialization TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1))
);

CREATE TABLE IF NOT EXISTS maintenance_tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id INTEGER NOT NULL REFERENCES assets(id),
    technician_id INTEGER REFERENCES technicians(id),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('ELECTRICAL','HVAC','PLUMBING','MECHANICAL','SAFETY')),
    priority TEXT NOT NULL CHECK (priority IN ('LOW','MEDIUM','HIGH','URGENT')),
    status TEXT NOT NULL CHECK (status IN ('OPEN','ASSIGNED','IN_PROGRESS','ON_HOLD','CLOSED')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    sla_target_at TEXT NOT NULL,
    closed_at TEXT,
    resolution TEXT
);

CREATE TABLE IF NOT EXISTS ticket_status_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id INTEGER NOT NULL REFERENCES maintenance_tickets(id) ON DELETE CASCADE,
    from_status TEXT NOT NULL,
    to_status TEXT NOT NULL,
    changed_at TEXT NOT NULL,
    note TEXT
);

CREATE INDEX IF NOT EXISTS idx_tickets_status ON maintenance_tickets(status);
CREATE INDEX IF NOT EXISTS idx_tickets_asset ON maintenance_tickets(asset_id);
CREATE INDEX IF NOT EXISTS idx_tickets_tech ON maintenance_tickets(technician_id);
CREATE INDEX IF NOT EXISTS idx_tickets_sla ON maintenance_tickets(sla_target_at);
CREATE INDEX IF NOT EXISTS idx_history_ticket ON ticket_status_history(ticket_id);
