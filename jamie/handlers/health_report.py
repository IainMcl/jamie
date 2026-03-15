"""Health report handler — pulls metrics from monitoring adapters, generates narrative."""

from __future__ import annotations

import logging

from jamie.adapters.monitoring.base import MonitoringAdapter
from jamie.ai import ask, load_prompt
from jamie.models import Alert, AlertStatus, Metric, Severity
from jamie.notify import notify

logger = logging.getLogger(__name__)


def _format_metrics(metrics: list[Metric]) -> str:
    if not metrics:
        return "No metrics available."
    lines = []
    for m in metrics:
        tags = ", ".join(f"{k}={v}" for k, v in m.tags.items()) if m.tags else ""
        lines.append(f"- {m.name}: {m.value}{m.unit} {f'({tags})' if tags else ''}")
    return "\n".join(lines)


def _format_alerts(alerts: list[Alert]) -> str:
    if not alerts:
        return "No active alerts."
    lines = []
    for a in alerts:
        lines.append(f"- [{a.severity.value}] {a.title} ({a.status.value}, source: {a.source})")
    return "\n".join(lines)


async def generate_health_report(
    adapters: list[MonitoringAdapter],
    *,
    send_notification: bool = True,
) -> str:
    """Generate a daily health report from all monitoring adapters.

    Args:
        adapters: Monitoring adapter instances.
        send_notification: Whether to send via notification channels.

    Returns:
        The AI-generated health report as markdown.
    """
    logger.info("Generating health report from %d adapter(s)", len(adapters))

    all_metrics: list[Metric] = []
    all_alerts: list[Alert] = []

    for adapter in adapters:
        try:
            metrics = await adapter.get_metrics("*", timeframe_minutes=1440)  # 24h
            all_metrics.extend(metrics)
        except Exception:
            logger.exception("Failed to fetch metrics from %s", type(adapter).__name__)

        try:
            alerts = await adapter.get_alerts()
            all_alerts.extend(alerts)
        except Exception:
            logger.exception("Failed to fetch alerts from %s", type(adapter).__name__)

    system_prompt = load_prompt("health")
    user_prompt = (
        f"## Metrics (last 24h)\n\n{_format_metrics(all_metrics)}\n\n"
        f"## Alerts\n\n{_format_alerts(all_alerts)}"
    )

    report = await ask(user_prompt, system=system_prompt, max_tokens=2048)

    if send_notification:
        has_active = any(a.status == AlertStatus.ACTIVE for a in all_alerts)
        severity = Severity.WARNING if has_active else Severity.INFO
        await notify(report, title="Daily Health Report", severity=severity)

    return report
