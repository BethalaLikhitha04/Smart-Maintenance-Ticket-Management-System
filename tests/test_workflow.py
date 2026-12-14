from datetime import datetime, timedelta

import pytest

from src.models import Category, Criticality, Priority, TicketStatus
from src.workflow import (
    ConflictError,
    calculate_priority,
    calculate_sla,
    is_sla_breached,
    validate_transition,
)


def test_valid_and_invalid_status_transitions():
    validate_transition(TicketStatus.OPEN, TicketStatus.ASSIGNED)
    validate_transition(TicketStatus.ASSIGNED, TicketStatus.IN_PROGRESS)
    validate_transition(TicketStatus.IN_PROGRESS, TicketStatus.CLOSED)
    validate_transition(TicketStatus.CLOSED, TicketStatus.OPEN)
    with pytest.raises(ConflictError):
        validate_transition(TicketStatus.OPEN, TicketStatus.CLOSED)


def test_priority_rules_are_deterministic():
    assert calculate_priority(Category.SAFETY, Criticality.CRITICAL) == Priority.URGENT
    assert calculate_priority(Category.HVAC, Criticality.HIGH) == Priority.HIGH
    assert calculate_priority(Category.MECHANICAL, Criticality.MEDIUM) == Priority.MEDIUM
    assert calculate_priority(Category.MECHANICAL, Criticality.LOW) == Priority.MEDIUM


def test_sla_deadlines_and_breach_check():
    start = datetime(2026, 1, 1, 8, 0, 0)
    assert calculate_sla(Priority.URGENT, start) == start + timedelta(hours=4)
    assert calculate_sla(Priority.LOW, start) == start + timedelta(hours=168)
    assert is_sla_breached(start + timedelta(hours=1), TicketStatus.OPEN,
                           start + timedelta(hours=2))
    assert not is_sla_breached(start + timedelta(hours=1), TicketStatus.CLOSED,
                               start + timedelta(hours=2))
