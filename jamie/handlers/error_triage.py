"""Error triage handler — queries monitoring adapters and triages errors with AI."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from jamie.adapters.monitoring.base import MonitoringAdapter
from jamie.adapters.source_control.base import SourceControlAdapter
from jamie.ai import ask, load_prompt
from jamie.models import MonitoringError, Severity
from jamie.notify import notify

logger = logging.getLogger(__name__)


def _format_errors(errors: list[MonitoringError]) -> str:
    if not errors:
        return "No errors found."
    lines = []
    for e in errors:
        lines.append(
            f"- **{e.title}** ({e.source})\n"
            f"  Severity: {e.severity.value} | Count: {e.count} | "
            f"Last seen: {e.last_seen or 'unknown'}\n"
            f"  {e.message[:200] if e.message else ''}"
        )
    return "\n".join(lines)


async def triage_errors(
    monitoring_adapters: list[MonitoringAdapter],
    source_adapters: list[SourceControlAdapter] | None = None,
    *,
    since_minutes: int = 60,
    send_notification: bool = True,
) -> str:
    """Query all monitoring adapters, triage errors with AI.

    Args:
        monitoring_adapters: Monitoring adapter instances.
        source_adapters: Optional source control adapters for PR correlation.
        since_minutes: Look back this many minutes for errors.
        send_notification: Whether to send via notification channels.

    Returns:
        The AI-generated triage report as markdown.
    """
    since = datetime.now(timezone.utc) - timedelta(minutes=since_minutes)
    logger.info("Triaging errors since %s across %d adapter(s)", since, len(monitoring_adapters))

    all_errors: list[MonitoringError] = []
    for adapter in monitoring_adapters:
        try:
            errors = await adapter.get_errors(since)
            all_errors.extend(errors)
        except Exception:
            logger.exception("Failed to fetch errors from %s", type(adapter).__name__)

    if not all_errors:
        msg = "No errors found in the last {since_minutes} minutes."
        if send_notification:
            await notify(msg, severity=Severity.INFO, title="Error Triage")
        return msg

    # Sort by count (most frequent first)
    all_errors.sort(key=lambda e: e.count, reverse=True)

    logger.info("Found %d errors to triage", len(all_errors))

    system_prompt = load_prompt("triage")
    user_prompt = f"## Recent Errors ({len(all_errors)} total)\n\n{_format_errors(all_errors[:30])}"

    report = await ask(user_prompt, system=system_prompt, max_tokens=3072)

    if send_notification:
        severity = Severity.ERROR if any(
            e.severity == Severity.CRITICAL for e in all_errors
        ) else Severity.WARNING
        await notify(
            report,
            title=f"Error Triage ({len(all_errors)} errors)",
            severity=severity,
        )

    return report
