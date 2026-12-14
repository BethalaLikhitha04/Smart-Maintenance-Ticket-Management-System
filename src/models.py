"""Domain types and immutable-ish data records."""

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Optional


class TicketStatus(str, Enum):
    OPEN = "OPEN"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    ON_HOLD = "ON_HOLD"
    CLOSED = "CLOSED"


class Priority(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    URGENT = "URGENT"


class Category(str, Enum):
    ELECTRICAL = "ELECTRICAL"
    HVAC = "HVAC"
    PLUMBING = "PLUMBING"
    MECHANICAL = "MECHANICAL"
    SAFETY = "SAFETY"


class Criticality(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass(frozen=True)
class Asset:
    id: int
    asset_tag: str
    name: str
    location: str
    criticality: Criticality
    active: bool = True

    def to_dict(self) -> dict:
        data = asdict(self)
        data["criticality"] = self.criticality.value
        data["active"] = self.active
        return data


@dataclass(frozen=True)
class Technician:
    id: int
    name: str
    specialization: str
    active: bool = True

    def to_dict(self) -> dict:
        data = asdict(self)
        data["active"] = self.active
        return data


@dataclass(frozen=True)
class Ticket:
    id: int
    asset_id: int
    technician_id: Optional[int]
    title: str
    description: str
    category: Category
    priority: Priority
    status: TicketStatus
    created_at: datetime
    updated_at: datetime
    sla_target_at: datetime
    closed_at: Optional[datetime] = None
    resolution: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "asset_id": self.asset_id,
            "technician_id": self.technician_id,
            "title": self.title,
            "description": self.description,
            "category": self.category.value,
            "priority": self.priority.value,
            "status": self.status.value,
            "created_at": format_datetime(self.created_at),
            "updated_at": format_datetime(self.updated_at),
            "sla_target_at": format_datetime(self.sla_target_at),
            "closed_at": format_datetime(self.closed_at) if self.closed_at else None,
            "resolution": self.resolution,
        }


@dataclass(frozen=True)
class StatusHistory:
    id: int
    ticket_id: int
    from_status: TicketStatus
    to_status: TicketStatus
    changed_at: datetime
    note: Optional[str]

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "ticket_id": self.ticket_id,
            "from_status": self.from_status.value,
            "to_status": self.to_status.value,
            "changed_at": format_datetime(self.changed_at),
            "note": self.note,
        }


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def format_datetime(value: datetime) -> str:
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc).replace(tzinfo=None)
    return value.replace(microsecond=0).isoformat(timespec="seconds") + "Z"


def parse_datetime(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1]
    parsed = datetime.fromisoformat(value)
    return parsed.replace(tzinfo=None)
