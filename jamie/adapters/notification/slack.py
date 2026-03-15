"""Slack notification adapter — sends via incoming webhook."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from jamie.adapters.notification.base import NotificationAdapter
from jamie.models import Notification, Severity
from jamie.registry import AdapterRegistry

logger = logging.getLogger(__name__)

_SEVERITY_EMOJI = {
    Severity.INFO: ":information_source:",
    Severity.WARNING: ":warning:",
    Severity.ERROR: ":x:",
    Severity.CRITICAL: ":rotating_light:",
}


@AdapterRegistry.register("notification", "slack")
class SlackAdapter(NotificationAdapter):
    """Sends notifications via Slack incoming webhook."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.webhook_url = config["webhook_url"]
        self.channel = config.get("channel")

    async def send(self, notification: Notification) -> None:
        emoji = _SEVERITY_EMOJI.get(notification.severity, "")
        parts = []
        if notification.title:
            parts.append(f"*{notification.title}*")
        parts.append(notification.message)
        if notification.url:
            parts.append(f"<{notification.url}|View>")

        text = f"{emoji} " + "\n".join(parts)

        payload: dict[str, Any] = {"text": text}
        if self.channel:
            payload["channel"] = self.channel

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(self.webhook_url, json=payload)
            if resp.status_code != 200:
                logger.warning("Slack webhook returned %s: %s", resp.status_code, resp.text)
