"""Datadog monitoring adapter."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from jamie.adapters.monitoring.base import MonitoringAdapter
from jamie.models import Alert, AlertStatus, Metric, MonitoringError, Severity
from jamie.registry import AdapterRegistry

logger = logging.getLogger(__name__)

API_BASE = "https://api.datadoghq.com/api"


@AdapterRegistry.register("monitoring", "datadog")
class DatadogAdapter(MonitoringAdapter):
    """Datadog API adapter."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.api_key = config["api_key"]
        self.app_key = config["app_key"]
        self.services: list[str] = config.get("services", [])
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=API_BASE,
                headers={
                    "DD-API-KEY": self.api_key,
                    "DD-APPLICATION-KEY": self.app_key,
                },
                timeout=30.0,
            )
        return self._client

    async def get_errors(
        self, since: datetime, severity: Severity | None = None
    ) -> list[MonitoringError]:
        errors = []
        since_ts = int(since.timestamp())

        for service in self.services:
            query = f"service:{service} status:error"
            resp = await self.client.get(
                "/v2/logs/events/search",
                params={
                    "filter[query]": query,
                    "filter[from]": f"{since_ts}",
                    "page[limit]": 50,
                    "sort": "-timestamp",
                },
            )
            if resp.status_code != 200:
                logger.warning("Datadog logs API returned %s for %s", resp.status_code, service)
                continue

            for event in resp.json().get("data", []):
                attrs = event.get("attributes", {})
                errors.append(
                    MonitoringError(
                        id=event.get("id", ""),
                        title=attrs.get("message", "")[:200],
                        message=attrs.get("message", ""),
                        severity=Severity.ERROR,
                        count=1,
                        last_seen=attrs.get("timestamp"),
                        source="datadog",
                        metadata={"service": service, "tags": attrs.get("tags", [])},
                    )
                )
        return errors

    async def get_error_detail(self, error_id: str) -> MonitoringError:
        resp = await self.client.get(f"/v2/logs/events/{error_id}")
        resp.raise_for_status()
        event = resp.json().get("data", {})
        attrs = event.get("attributes", {})

        return MonitoringError(
            id=event.get("id", ""),
            title=attrs.get("message", "")[:200],
            message=attrs.get("message", ""),
            severity=Severity.ERROR,
            source="datadog",
            metadata=attrs,
        )

    async def get_metrics(self, query: str, timeframe_minutes: int = 60) -> list[Metric]:
        now = int(datetime.now(timezone.utc).timestamp())
        start = now - (timeframe_minutes * 60)

        resp = await self.client.get(
            "/v1/query",
            params={"query": query, "from": start, "to": now},
        )
        if resp.status_code != 200:
            logger.warning("Datadog metrics query failed: %s", resp.status_code)
            return []

        metrics = []
        for series in resp.json().get("series", []):
            pointlist = series.get("pointlist", [])
            if pointlist:
                last_point = pointlist[-1]
                metrics.append(
                    Metric(
                        name=series.get("metric", query),
                        value=last_point[1] if len(last_point) > 1 else 0,
                        unit=series.get("unit", [{}])[0].get("name", "") if series.get("unit") else "",
                        tags={t.split(":")[0]: t.split(":", 1)[1] for t in series.get("tag_set", []) if ":" in t},
                    )
                )
        return metrics

    async def get_alerts(self, status: AlertStatus | None = None) -> list[Alert]:
        resp = await self.client.get("/v1/monitor", params={"page": 0, "page_size": 50})
        if resp.status_code != 200:
            logger.warning("Datadog monitors API returned %s", resp.status_code)
            return []

        alerts = []
        for monitor in resp.json():
            overall_state = monitor.get("overall_state", "")
            if overall_state == "OK" and status == AlertStatus.ACTIVE:
                continue

            dd_status = {
                "Alert": AlertStatus.ACTIVE,
                "Warn": AlertStatus.ACTIVE,
                "OK": AlertStatus.RESOLVED,
                "No Data": AlertStatus.ACTIVE,
            }.get(overall_state, AlertStatus.ACTIVE)

            if status and dd_status != status:
                continue

            alerts.append(
                Alert(
                    id=str(monitor["id"]),
                    title=monitor.get("name", ""),
                    status=dd_status,
                    severity=Severity.ERROR if overall_state == "Alert" else Severity.WARNING,
                    source="datadog",
                    metadata={"type": monitor.get("type", ""), "tags": monitor.get("tags", [])},
                )
            )
        return alerts
