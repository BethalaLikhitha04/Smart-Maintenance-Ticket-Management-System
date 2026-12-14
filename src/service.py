"""Application service coordinating validation, persistence, and domain rules."""

from datetime import datetime
from typing import Optional

from .database import Database
from .models import Category, Priority, TicketStatus, utc_now, format_datetime
from .workflow import (
    ConflictError,
    NotFoundError,
    ValidationError,
    calculate_priority,
    calculate_sla,
    validate_transition,
)


class TicketService:
    def __init__(self, database: Database):
        self.database = database

    def create_ticket(self, asset_id: int, title: str, description: str,
                      category: str) -> dict:
        if not title or not title.strip():
            raise ValidationError("title is required")
        if not description or not description.strip():
            raise ValidationError("description is required")
        try:
            ticket_category = Category(category.upper())
        except ValueError:
            raise ValidationError("Invalid maintenance category")

        asset = self.database.get_asset(asset_id)
        if asset is None:
            raise NotFoundError("Asset not found")

        created_at = utc_now()
        priority = calculate_priority(ticket_category, asset.criticality)
        sla_target = calculate_sla(priority, created_at)
        ticket = self.database.create_ticket(
            asset_id=asset.id,
            title=title.strip(),
            description=description.strip(),
            category=ticket_category,
            priority=priority,
            created_at=format_datetime(created_at),
            sla_target_at=format_datetime(sla_target),
        )
        return ticket.to_dict()

    def get_ticket(self, ticket_id: int) -> dict:
        ticket = self.database.get_ticket(ticket_id)
        if ticket is None:
            raise NotFoundError("Ticket not found")
        return ticket.to_dict()

    def list_tickets(self, status: Optional[str] = None) -> list[dict]:
        if status:
            try:
                status = TicketStatus(status.upper()).value
            except ValueError:
                raise ValidationError("Invalid ticket status")
        return [ticket.to_dict() for ticket in self.database.list_tickets(status)]

    def transition_ticket(self, ticket_id: int, target_status: str,
                          technician_id: Optional[int] = None,
                          note: Optional[str] = None,
                          resolution: Optional[str] = None) -> dict:
        ticket = self.database.get_ticket(ticket_id)
        if ticket is None:
            raise NotFoundError("Ticket not found")
        try:
            target = TicketStatus(target_status.upper())
        except (AttributeError, ValueError):
            raise ValidationError("Invalid ticket status")

        validate_transition(ticket.status, target)
        if target == TicketStatus.ASSIGNED:
            if technician_id is None:
                raise ValidationError("technician_id is required for ASSIGNED")
            technician = self.database.get_technician(technician_id)
            if technician is None or not technician.active:
                raise NotFoundError("Active technician not found")
        if target == TicketStatus.CLOSED and not resolution:
            raise ValidationError("resolution is required when closing")

        if ticket.status == TicketStatus.CLOSED and target != TicketStatus.OPEN:
            raise ConflictError("Closed tickets must be reopened before editing")

        changed_at = format_datetime(utc_now())
        updated = self.database.transition_ticket(
            ticket_id=ticket_id,
            target_status=target,
            technician_id=technician_id,
            changed_at=changed_at,
            note=note,
            resolution=resolution,
        )
        return updated.to_dict()

    def get_history(self, ticket_id: int) -> list[dict]:
        if self.database.get_ticket(ticket_id) is None:
            raise NotFoundError("Ticket not found")
        return [item.to_dict() for item in self.database.get_history(ticket_id)]

    def sla_breaches(self, at_risk_hours: int = 24) -> list[dict]:
        if at_risk_hours < 1:
            raise ValidationError("at_risk_hours must be at least 1")
        now = format_datetime(utc_now())
        return self.database.sla_report(now, at_risk_hours)
