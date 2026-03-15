"""Abstract base class for notification adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from jamie.models import Notification


class NotificationAdapter(ABC):
    """Interface for notification integrations (terminal, Slack, etc.)."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config

    @abstractmethod
    async def send(self, notification: Notification) -> None:
        """Send a notification."""
