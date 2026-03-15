"""APScheduler integration for Jamie's scheduled tasks."""

from __future__ import annotations

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from jamie.config import get_config

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None


def get_scheduler() -> AsyncIOScheduler:
    """Return the global scheduler singleton."""
    global _scheduler
    if _scheduler is None:
        _scheduler = AsyncIOScheduler()
    return _scheduler


def setup_scheduler() -> AsyncIOScheduler:
    """Configure scheduled jobs from config and return the scheduler.

    Handlers register their own jobs here as they are implemented
    in later phases.
    """
    scheduler = get_scheduler()
    config = get_config()

    logger.info(
        "Scheduler configured (health=%s, work=%s, monitor_poll=%dm)",
        config.schedule.health_report_cron,
        config.schedule.work_check_cron,
        config.schedule.monitoring_poll_interval_min,
    )

    return scheduler
