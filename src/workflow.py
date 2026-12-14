"""Validation and deterministic business rules."""

from datetime import datetime, timedelta

from .models import Category, Criticality, Priority, TicketStatus


class DomainError(Exception):
    """Base exception for invalid domain operations."""


class ValidationError(DomainError):
    """Invalid input."""


class NotFoundError(DomainError):
    """Requested record does not exist."""


class ConflictError(DomainError):
    """Operation conflicts with the current ticket state."""


ALLOWED_TRANSITIONS = {
    TicketStatus.OPEN: {TicketStatus.ASSIGNED, TicketStatus.ON_HOLD},
    TicketStatus.ASSIGNED: {TicketStatus.IN_PROGRESS, TicketStatus.ON_HOLD, TicketStatus.OPEN},
    TicketStatus.IN_PROGRESS: {TicketStatus.ON_HOLD, TicketStatus.CLOSED},
    TicketStatus.ON_HOLD: {TicketStatus.ASSIGNED, TicketStatus.IN_PROGRESS, TicketStatus.OPEN},
    TicketStatus.CLOSED: {TicketStatus.OPEN},
}


def validate_transition(current: TicketStatus, target: TicketStatus) -> None:
    if target not in ALLOWED_TRANSITIONS.get(current, set()):
        raise ConflictError(
            f"Invalid transition: {current.value} -> {target.value}"
        )


def calculate_priority(category: Category, criticality: Criticality) -> Priority:
    criticality_points = {
        Criticality.LOW: 0,
        Criticality.MEDIUM: 1,
        Criticality.HIGH: 2,
        Criticality.CRITICAL: 3,
    }
    category_points = {
        Category.SAFETY: 3,
        Category.ELECTRICAL: 2,
        Category.HVAC: 1,
        Category.PLUMBING: 1,
        Category.MECHANICAL: 1,
    }
    score = criticality_points[criticality] + category_points[category]
    if score >= 5:
        return Priority.URGENT
    if score >= 3:
        return Priority.HIGH
    if score >= 1:
        return Priority.MEDIUM
    return Priority.LOW


def calculate_sla(priority: Priority, created_at: datetime) -> datetime:
    hours = {
        Priority.URGENT: 4,
        Priority.HIGH: 24,
        Priority.MEDIUM: 72,
        Priority.LOW: 168,
    }
    return created_at + timedelta(hours=hours[priority])


def is_sla_breached(sla_target_at: datetime, status: TicketStatus,
                    now: datetime) -> bool:
    return status != TicketStatus.CLOSED and now > sla_target_at
