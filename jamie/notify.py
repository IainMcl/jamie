"""Notification router — sends to all configured notification adapters."""

from __future__ import annotations

import logging
from typing import Any

from jamie.adapters.notification.base import NotificationAdapter
from jamie.config import get_config
from jamie.models import Notification, Severity
from jamie.registry import AdapterRegistry

logger = logging.getLogger(__name__)

_adapters: list[NotificationAdapter] | None = None


def _get_adapters() -> list[NotificationAdapter]:
    global _adapters
    if _adapters is None:
        config = get_config()
        _adapters = AdapterRegistry.instantiate_from_config(
            "notification", config.notifications.channels
        )
    return _adapters


async def notify(
    message: str,
    *,
    severity: Severity = Severity.INFO,
    title: str | None = None,
    url: str | None = None,
    channel: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Send a notification to all configured channels."""
    notification = Notification(
        message=message,
        severity=severity,
        title=title,
        url=url,
        channel=channel,
        metadata=metadata or {},
    )

    adapters = _get_adapters()
    for adapter in adapters:
        try:
            await adapter.send(notification)
        except Exception:
            logger.exception("Failed to send notification via %s", type(adapter).__name__)


def reset_adapters() -> None:
    """Reset cached adapters (for testing)."""
    global _adapters
    _adapters = None
