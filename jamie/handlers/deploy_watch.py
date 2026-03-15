"""Deploy watch handler — monitors deployments via source control + monitoring."""

from __future__ import annotations

import asyncio
import logging

from jamie.adapters.monitoring.base import MonitoringAdapter
from jamie.adapters.source_control.base import SourceControlAdapter
from jamie.models import Deployment, MonitoringError, Severity
from jamie.notify import notify

logger = logging.getLogger(__name__)


async def watch_deployment(
    deployment: Deployment,
    source_adapter: SourceControlAdapter,
    monitoring_adapters: list[MonitoringAdapter],
    *,
    duration_minutes: int = 30,
    check_interval_minutes: int = 2,
) -> str:
    """Watch a deployment for errors over a configurable period.

    Args:
        deployment: The deployment to watch.
        source_adapter: Source control adapter (for context).
        monitoring_adapters: Monitoring adapters to check for errors.
        duration_minutes: How long to watch.
        check_interval_minutes: How often to check.

    Returns:
        Final status report.
    """
    repo = deployment.repo
    sha = deployment.sha[:7] if deployment.sha else "?"
    env = deployment.environment or "production"

    logger.info("Watching deploy %s@%s to %s for %dm", repo, sha, env, duration_minutes)
    await notify(
        f"Watching deployment {repo}@{sha} to {env} for {duration_minutes} minutes",
        title="Deploy Watch Started",
        severity=Severity.INFO,
    )

    checks_total = duration_minutes // check_interval_minutes
    errors_seen: list[MonitoringError] = []

    from datetime import datetime, timezone

    watch_start = datetime.now(timezone.utc)

    for check_num in range(1, checks_total + 1):
        await asyncio.sleep(check_interval_minutes * 60)

        for adapter in monitoring_adapters:
            try:
                new_errors = await adapter.get_errors(watch_start, severity=Severity.ERROR)
                errors_seen.extend(new_errors)
            except Exception:
                logger.exception("Error checking %s during deploy watch", type(adapter).__name__)

        if errors_seen:
            unique_errors = {e.id: e for e in errors_seen}
            logger.warning(
                "Deploy watch check %d/%d: %d unique errors detected",
                check_num, checks_total, len(unique_errors),
            )

    # Generate final report
    if errors_seen:
        unique = {e.id: e for e in errors_seen}
        error_summary = "\n".join(
            f"- {e.title} (count: {e.count}, source: {e.source})"
            for e in unique.values()
        )
        report = (
            f"Deploy {repo}@{sha} to {env}: **{len(unique)} errors detected**\n\n"
            f"{error_summary}\n\n"
            f"Consider investigating or rolling back."
        )
        await notify(report, title="Deploy Watch Alert", severity=Severity.ERROR)
    else:
        report = f"Deploy {repo}@{sha} to {env}: **Healthy** — no errors in {duration_minutes} minutes"
        await notify(report, title="Deploy Watch Complete", severity=Severity.INFO)

    return report
