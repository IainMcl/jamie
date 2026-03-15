"""macOS notification adapter — sends via osascript."""

from __future__ import annotations

import asyncio
import logging
import shlex
from typing import Any

from jamie.adapters.notification.base import NotificationAdapter
from jamie.models import Notification
from jamie.registry import AdapterRegistry

logger = logging.getLogger(__name__)


@AdapterRegistry.register("notification", "macos")
class MacOSAdapter(NotificationAdapter):
    """Sends notifications via macOS Notification Center using osascript."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)

    async def send(self, notification: Notification) -> None:
        title = shlex.quote(notification.title or "Jamie")
        message = shlex.quote(notification.message)
        script = f'display notification {message} with title {title}'

        proc = await asyncio.create_subprocess_exec(
            "osascript", "-e", script,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            logger.warning("osascript failed: %s", stderr.decode().strip())
