"""GitHub comment notification adapter — posts to PR/issue comments."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from jamie.adapters.notification.base import NotificationAdapter
from jamie.models import Notification
from jamie.registry import AdapterRegistry

logger = logging.getLogger(__name__)


@AdapterRegistry.register("notification", "github_comment")
class GitHubCommentAdapter(NotificationAdapter):
    """Posts notifications as GitHub PR or issue comments.

    Requires 'repo' and 'issue_number' in notification metadata to know where to post.
    Falls back to logging if metadata is missing.
    """

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.token = config.get("token", "")

    async def send(self, notification: Notification) -> None:
        repo = notification.metadata.get("repo")
        issue_number = notification.metadata.get("issue_number")

        if not repo or not issue_number:
            logger.debug(
                "GitHubCommentAdapter: skipping (no repo/issue_number in metadata)"
            )
            return

        body = ""
        if notification.title:
            body += f"**{notification.title}**\n\n"
        body += notification.message

        url = f"https://api.github.com/repos/{repo}/issues/{issue_number}/comments"
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github.v3+json",
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, json={"body": body}, headers=headers)
            if resp.status_code not in (200, 201):
                logger.warning("GitHub comment API returned %s: %s", resp.status_code, resp.text)
