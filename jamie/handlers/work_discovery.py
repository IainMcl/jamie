"""Work discovery handler — query work trackers and present assigned work."""

from __future__ import annotations

import logging

from jamie.adapters.work_tracking.base import WorkTrackingAdapter
from jamie.ai import ask, load_prompt
from jamie.models import Severity, Ticket
from jamie.notify import notify

logger = logging.getLogger(__name__)


def _format_tickets(tickets: list[Ticket]) -> str:
    if not tickets:
        return "No tickets assigned."
    lines = []
    for t in tickets:
        lines.append(
            f"- **{t.id}**: {t.title} "
            f"(Priority: {t.priority or 'unset'}, Status: {t.status.value})\n"
            f"  {t.description[:200] if t.description else '(no description)'}"
        )
    return "\n".join(lines)


async def discover_work(
    adapters: list[WorkTrackingAdapter],
    *,
    send_notification: bool = True,
) -> str:
    """Query all work tracking adapters and generate a prioritized work plan.

    Args:
        adapters: List of work tracking adapter instances.
        send_notification: Whether to notify via configured channels.

    Returns:
        The AI-generated work plan as markdown.
    """
    logger.info("Discovering assigned work across %d adapter(s)", len(adapters))

    all_tickets: list[Ticket] = []
    for adapter in adapters:
        try:
            tickets = await adapter.get_assigned_work()
            all_tickets.extend(tickets)
        except Exception:
            logger.exception("Failed to fetch work from %s", type(adapter).__name__)

    if not all_tickets:
        msg = "No assigned work found across any configured trackers."
        if send_notification:
            await notify(msg, severity=Severity.INFO, title="Work Discovery")
        return msg

    logger.info("Found %d assigned tickets", len(all_tickets))

    system_prompt = load_prompt("work_discovery")
    user_prompt = f"## Assigned Tickets\n\n{_format_tickets(all_tickets)}"

    plan = await ask(user_prompt, system=system_prompt, max_tokens=2048)

    if send_notification:
        await notify(
            plan,
            title=f"Work Plan ({len(all_tickets)} tickets)",
            severity=Severity.INFO,
        )

    return plan
