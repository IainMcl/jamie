"""Jira work tracking adapter."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from jamie.adapters.work_tracking.base import WorkTrackingAdapter
from jamie.models import Ticket, TicketStatus
from jamie.registry import AdapterRegistry

logger = logging.getLogger(__name__)

_JIRA_STATUS_MAP = {
    "to do": TicketStatus.TODO,
    "open": TicketStatus.TODO,
    "backlog": TicketStatus.TODO,
    "in progress": TicketStatus.IN_PROGRESS,
    "in development": TicketStatus.IN_PROGRESS,
    "in review": TicketStatus.IN_REVIEW,
    "review": TicketStatus.IN_REVIEW,
    "done": TicketStatus.DONE,
    "closed": TicketStatus.DONE,
    "resolved": TicketStatus.DONE,
}


def _map_status(jira_status: str) -> TicketStatus:
    return _JIRA_STATUS_MAP.get(jira_status.lower(), TicketStatus.TODO)


def _parse_ticket(issue: dict, base_url: str) -> Ticket:
    fields = issue["fields"]
    assignee = fields.get("assignee") or {}
    priority = fields.get("priority") or {}
    labels = fields.get("labels") or []

    return Ticket(
        id=issue["key"],
        title=fields.get("summary", ""),
        description=fields.get("description") or "",
        status=_map_status((fields.get("status") or {}).get("name", "")),
        priority=priority.get("name", ""),
        assignee=assignee.get("displayName", ""),
        url=f"{base_url}/browse/{issue['key']}",
        labels=labels,
        source="jira",
    )


@AdapterRegistry.register("work_tracking", "jira")
class JiraAdapter(WorkTrackingAdapter):
    """Jira Cloud REST API adapter."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.base_url = config["base_url"].rstrip("/")
        self.email = config["email"]
        self.api_token = config["api_token"]
        self.project = config.get("project", "")
        self.assignee = config.get("assignee", "")
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=f"{self.base_url}/rest/api/3",
                auth=(self.email, self.api_token),
                headers={"Accept": "application/json"},
                timeout=30.0,
            )
        return self._client

    async def get_assigned_work(self, user: str | None = None) -> list[Ticket]:
        assignee = user or self.assignee or "currentUser()"
        jql = f"assignee = {assignee} AND status != Done AND status != Closed"
        if self.project:
            jql += f" AND project = {self.project}"
        jql += " ORDER BY priority ASC, updated DESC"

        resp = await self.client.get("/search", params={"jql": jql, "maxResults": 50})
        resp.raise_for_status()
        data = resp.json()

        return [_parse_ticket(issue, self.base_url) for issue in data.get("issues", [])]

    async def get_ticket(self, ticket_id: str) -> Ticket:
        resp = await self.client.get(f"/issue/{ticket_id}")
        resp.raise_for_status()
        return _parse_ticket(resp.json(), self.base_url)

    async def get_ticket_context(self, ticket_id: str) -> dict[str, Any]:
        resp = await self.client.get(
            f"/issue/{ticket_id}",
            params={"expand": "changelog", "fields": "comment,attachment,issuelinks"},
        )
        resp.raise_for_status()
        data = resp.json()
        fields = data.get("fields", {})

        comments = []
        for c in (fields.get("comment", {}).get("comments", [])):
            comments.append({
                "author": c.get("author", {}).get("displayName", ""),
                "body": c.get("body", ""),
                "created": c.get("created", ""),
            })

        links = []
        for link in fields.get("issuelinks", []):
            linked_issue = link.get("outwardIssue") or link.get("inwardIssue") or {}
            if linked_issue:
                links.append({
                    "type": link.get("type", {}).get("name", ""),
                    "key": linked_issue.get("key", ""),
                    "summary": linked_issue.get("fields", {}).get("summary", ""),
                })

        return {"comments": comments, "links": links}

    async def update_ticket(
        self, ticket_id: str, status: TicketStatus | None = None, **fields: Any
    ) -> None:
        if fields:
            update_fields = {}
            for key, value in fields.items():
                update_fields[key] = value
            resp = await self.client.put(f"/issue/{ticket_id}", json={"fields": update_fields})
            resp.raise_for_status()

        if status:
            # Jira transitions require looking up the transition ID
            resp = await self.client.get(f"/issue/{ticket_id}/transitions")
            resp.raise_for_status()
            transitions = resp.json().get("transitions", [])

            target_names = {
                TicketStatus.TODO: {"to do", "open", "backlog"},
                TicketStatus.IN_PROGRESS: {"in progress", "in development"},
                TicketStatus.IN_REVIEW: {"in review", "review"},
                TicketStatus.DONE: {"done", "closed", "resolved"},
            }
            names = target_names.get(status, set())

            for t in transitions:
                if t["to"]["name"].lower() in names:
                    await self.client.post(
                        f"/issue/{ticket_id}/transitions",
                        json={"transition": {"id": t["id"]}},
                    )
                    break
