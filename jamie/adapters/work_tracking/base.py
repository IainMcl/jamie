"""Abstract base class for work tracking adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from jamie.models import Ticket, TicketStatus


class WorkTrackingAdapter(ABC):
    """Interface for work tracking integrations (Jira, Linear, etc.)."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config

    @abstractmethod
    async def get_assigned_work(self, user: str | None = None) -> list[Ticket]:
        """Fetch tickets assigned to a user (or the configured default)."""

    @abstractmethod
    async def get_ticket(self, ticket_id: str) -> Ticket:
        """Fetch a single ticket by ID."""

    @abstractmethod
    async def get_ticket_context(self, ticket_id: str) -> dict[str, Any]:
        """Fetch extended context for a ticket (comments, linked issues, etc.)."""

    @abstractmethod
    async def update_ticket(
        self, ticket_id: str, status: TicketStatus | None = None, **fields: Any
    ) -> None:
        """Update a ticket's status or other fields."""
