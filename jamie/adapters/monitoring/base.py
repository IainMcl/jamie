"""Abstract base class for monitoring adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from jamie.models import Alert, AlertStatus, Metric, MonitoringError, Severity


class MonitoringAdapter(ABC):
    """Interface for monitoring integrations (Sentry, Datadog, etc.)."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config

    @abstractmethod
    async def get_errors(
        self,
        since: datetime,
        severity: Severity | None = None,
    ) -> list[MonitoringError]:
        """Fetch errors/exceptions since a given time."""

    @abstractmethod
    async def get_error_detail(self, error_id: str) -> MonitoringError:
        """Fetch detailed information about a specific error."""

    @abstractmethod
    async def get_metrics(
        self, query: str, timeframe_minutes: int = 60
    ) -> list[Metric]:
        """Fetch metrics matching a query over a timeframe."""

    @abstractmethod
    async def get_alerts(
        self, status: AlertStatus | None = None
    ) -> list[Alert]:
        """Fetch alerts, optionally filtered by status."""
