"""Terminal notification adapter — prints to stdout."""

from __future__ import annotations

from typing import Any

from jamie.adapters.notification.base import NotificationAdapter
from jamie.models import Notification, Severity
from jamie.registry import AdapterRegistry

_SEVERITY_PREFIX = {
    Severity.INFO: "[INFO]",
    Severity.WARNING: "[WARN]",
    Severity.ERROR: "[ERROR]",
    Severity.CRITICAL: "[CRIT]",
}


@AdapterRegistry.register("notification", "terminal")
class TerminalAdapter(NotificationAdapter):
    """Prints notifications to the terminal."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)

    async def send(self, notification: Notification) -> None:
        prefix = _SEVERITY_PREFIX.get(notification.severity, "[INFO]")
        parts = [prefix]
        if notification.title:
            parts.append(notification.title)
        parts.append(notification.message)
        if notification.url:
            parts.append(f"({notification.url})")
        print(" ".join(parts))
