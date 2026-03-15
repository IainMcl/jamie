"""Sentry monitoring adapter."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from jamie.adapters.monitoring.base import MonitoringAdapter
from jamie.models import Alert, AlertStatus, Metric, MonitoringError, Severity
from jamie.registry import AdapterRegistry

logger = logging.getLogger(__name__)

API_BASE = "https://sentry.io/api/0"

_SENTRY_LEVEL_MAP = {
    "fatal": Severity.CRITICAL,
    "error": Severity.ERROR,
    "warning": Severity.WARNING,
    "info": Severity.INFO,
}


@AdapterRegistry.register("monitoring", "sentry")
class SentryAdapter(MonitoringAdapter):
    """Sentry API adapter."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.auth_token = config["auth_token"]
        self.org = config["org"]
        self.projects: list[str] = config.get("projects", [])
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=API_BASE,
                headers={"Authorization": f"Bearer {self.auth_token}"},
                timeout=30.0,
            )
        return self._client

    async def get_errors(
        self, since: datetime, severity: Severity | None = None
    ) -> list[MonitoringError]:
        errors = []
        for project in self.projects:
            params: dict[str, str] = {
                "query": f"is:unresolved firstSeen:>{since.isoformat()}",
                "sort": "freq",
            }
            if severity:
                params["query"] += f" level:{severity.value}"

            resp = await self.client.get(
                f"/projects/{self.org}/{project}/issues/", params=params
            )
            resp.raise_for_status()

            for issue in resp.json():
                level = issue.get("level", "error")
                errors.append(
                    MonitoringError(
                        id=str(issue["id"]),
                        title=issue.get("title", ""),
                        message=issue.get("culprit", ""),
                        severity=_SENTRY_LEVEL_MAP.get(level, Severity.ERROR),
                        count=issue.get("count", 1),
                        first_seen=issue.get("firstSeen"),
                        last_seen=issue.get("lastSeen"),
                        source="sentry",
                        url=issue.get("permalink", ""),
                        metadata={"project": project},
                    )
                )
        return errors

    async def get_error_detail(self, error_id: str) -> MonitoringError:
        resp = await self.client.get(f"/issues/{error_id}/")
        resp.raise_for_status()
        issue = resp.json()

        # Also fetch the latest event for stack trace
        event_resp = await self.client.get(f"/issues/{error_id}/events/latest/")
        event_data = {}
        if event_resp.status_code == 200:
            event_data = event_resp.json()

        level = issue.get("level", "error")
        return MonitoringError(
            id=str(issue["id"]),
            title=issue.get("title", ""),
            message=issue.get("culprit", ""),
            severity=_SENTRY_LEVEL_MAP.get(level, Severity.ERROR),
            count=issue.get("count", 1),
            first_seen=issue.get("firstSeen"),
            last_seen=issue.get("lastSeen"),
            source="sentry",
            url=issue.get("permalink", ""),
            metadata={
                "stacktrace": event_data.get("entries", []),
                "tags": event_data.get("tags", []),
            },
        )

    async def get_metrics(self, query: str, timeframe_minutes: int = 60) -> list[Metric]:
        # Sentry has limited metrics API; return empty for now
        logger.debug("Sentry metrics not fully supported; query=%s", query)
        return []

    async def get_alerts(self, status: AlertStatus | None = None) -> list[Alert]:
        resp = await self.client.get(
            f"/organizations/{self.org}/incidents/",
            params={"status": "open"} if status == AlertStatus.ACTIVE else {},
        )
        if resp.status_code != 200:
            logger.warning("Sentry incidents API returned %s", resp.status_code)
            return []

        alerts = []
        for incident in resp.json():
            alerts.append(
                Alert(
                    id=str(incident["id"]),
                    title=incident.get("title", ""),
                    status=AlertStatus.ACTIVE
                    if incident.get("status") == "open"
                    else AlertStatus.RESOLVED,
                    severity=Severity.ERROR,
                    source="sentry",
                    triggered_at=incident.get("dateStarted"),
                )
            )
        return alerts
