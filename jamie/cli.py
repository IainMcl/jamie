"""Jamie CLI — Typer-based command-line interface."""

from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path
from typing import Annotated, Optional

import typer

app = typer.Typer(
    name="jamie",
    help="AI coding agent for day-to-day development work.",
    no_args_is_help=True,
)


def _parse_pr_url(url: str) -> tuple[str, int]:
    """Parse a GitHub PR URL into (owner/repo, pr_number).

    Accepts:
        https://github.com/owner/repo/pull/123
        owner/repo#123
        owner/repo 123
    """
    m = re.match(r"https?://github\.com/([^/]+/[^/]+)/pull/(\d+)", url)
    if m:
        return m.group(1), int(m.group(2))
    m = re.match(r"([^/]+/[^/]+)#(\d+)", url)
    if m:
        return m.group(1), int(m.group(2))
    parts = url.strip().split()
    if len(parts) == 2 and "/" in parts[0] and parts[1].isdigit():
        return parts[0], int(parts[1])
    raise typer.BadParameter(
        f"Cannot parse PR reference: {url!r}. "
        "Expected: https://github.com/owner/repo/pull/123 or owner/repo#123"
    )


def _get_config(config_path: Path | None = None):
    from jamie.config import load_config
    from jamie.registry import AdapterRegistry

    cfg = load_config(config_path)
    AdapterRegistry.discover_adapters()
    return cfg


def _get_source_adapters(cfg):
    from jamie.registry import AdapterRegistry

    adapters = AdapterRegistry.instantiate_from_config("source_control", cfg.source_control)
    if not adapters:
        typer.echo("No source control adapters configured.", err=True)
        raise typer.Exit(1)
    return adapters


def _get_monitoring_adapters(cfg):
    from jamie.registry import AdapterRegistry

    adapters = AdapterRegistry.instantiate_from_config("monitoring", cfg.monitoring)
    if not adapters:
        typer.echo("No monitoring adapters configured.", err=True)
        raise typer.Exit(1)
    return adapters


def _get_work_adapters(cfg):
    from jamie.registry import AdapterRegistry

    adapters = AdapterRegistry.instantiate_from_config("work_tracking", cfg.work_tracking)
    if not adapters:
        typer.echo("No work tracking adapters configured.", err=True)
        raise typer.Exit(1)
    return adapters


# --- Commands ---


@app.command()
def serve(
    host: str = "127.0.0.1",
    port: int = 8787,
    reload: bool = False,
) -> None:
    """Start the Jamie webhook server."""
    import uvicorn

    from jamie.registry import AdapterRegistry

    AdapterRegistry.discover_adapters()
    typer.echo(f"Starting Jamie server on {host}:{port}")
    uvicorn.run("jamie.server:app", host=host, port=port, reload=reload, log_level="info")


@app.command()
def status(
    config_path: Annotated[
        Optional[Path], typer.Option("--config", "-c", help="Path to config.yaml")
    ] = None,
) -> None:
    """Show Jamie configuration and adapter status."""
    from jamie.registry import AdapterRegistry

    cfg = _get_config(config_path)

    typer.echo("Jamie Status")
    typer.echo("=" * 40)
    typer.echo(f"AI Model: {cfg.ai.model}")
    typer.echo(f"API Key:  {'configured' if cfg.ai.api_key else 'not set'}")
    typer.echo()

    categories = [
        ("Source Control", "source_control", cfg.source_control),
        ("Monitoring", "monitoring", cfg.monitoring),
        ("Work Tracking", "work_tracking", cfg.work_tracking),
        ("Notifications", "notification", cfg.notifications.channels),
    ]

    for display_name, registry_key, entries in categories:
        adapter_names = [e.get("adapter", "?") for e in entries]
        registered = AdapterRegistry.get_all_for_category(registry_key)
        typer.echo(f"{display_name}:")
        if adapter_names:
            for a in adapter_names:
                marker = "+" if a in registered else "?"
                typer.echo(f"  [{marker}] {a}")
        else:
            typer.echo("  (none configured)")
        typer.echo()

    typer.echo("Schedule:")
    typer.echo(f"  Health report: {cfg.schedule.health_report_cron}")
    typer.echo(f"  Work check:   {cfg.schedule.work_check_cron}")
    typer.echo(f"  Monitor poll:  every {cfg.schedule.monitoring_poll_interval_min}min")


@app.command()
def review(
    pr_ref: Annotated[str, typer.Argument(help="PR URL or owner/repo#number")],
    no_post: Annotated[bool, typer.Option("--no-post", help="Don't post review to GitHub")] = False,
    config_path: Annotated[Optional[Path], typer.Option("--config", "-c")] = None,
) -> None:
    """Review a pull request with AI."""
    from jamie.handlers.pr_review import review_pr

    configure_logging()
    cfg = _get_config(config_path)
    repo, pr_number = _parse_pr_url(pr_ref)
    adapter = _get_source_adapters(cfg)[0]

    result = asyncio.run(review_pr(adapter, repo, pr_number, post_review=not no_post))

    typer.echo()
    typer.echo(f"Review for PR #{pr_number} in {repo}")
    typer.echo("=" * 50)
    typer.echo(f"Approved: {result.approved}")
    typer.echo(f"Summary: {result.summary}")
    if result.comments:
        typer.echo(f"\nComments ({len(result.comments)}):")
        for c in result.comments:
            typer.echo(f"  [{c.severity.value}] {c.path}:{c.line} — {c.body}")
    else:
        typer.echo("\nNo issues found.")


@app.command()
def comments(
    pr_ref: Annotated[str, typer.Argument(help="PR URL or owner/repo#number")],
    no_push: Annotated[bool, typer.Option("--no-push", help="Don't push auto-fixes")] = False,
    config_path: Annotated[Optional[Path], typer.Option("--config", "-c")] = None,
) -> None:
    """Process review comments on a pull request."""
    from jamie.handlers.pr_comments import handle_pr_comments

    configure_logging()
    cfg = _get_config(config_path)
    repo, pr_number = _parse_pr_url(pr_ref)
    adapter = _get_source_adapters(cfg)[0]

    summary = asyncio.run(handle_pr_comments(adapter, repo, pr_number, auto_push=not no_push))
    typer.echo()
    typer.echo(summary.format_summary())


@app.command()
def work(
    config_path: Annotated[Optional[Path], typer.Option("--config", "-c")] = None,
) -> None:
    """Show assigned work and generate a plan for the day."""
    from jamie.handlers.work_discovery import discover_work

    configure_logging()
    cfg = _get_config(config_path)
    adapters = _get_work_adapters(cfg)

    plan = asyncio.run(discover_work(adapters, send_notification=False))
    typer.echo(plan)


@app.command()
def triage(
    since: Annotated[int, typer.Option(help="Look back N minutes")] = 60,
    config_path: Annotated[Optional[Path], typer.Option("--config", "-c")] = None,
) -> None:
    """Triage recent production errors."""
    from jamie.handlers.error_triage import triage_errors

    configure_logging()
    cfg = _get_config(config_path)
    monitoring = _get_monitoring_adapters(cfg)

    report = asyncio.run(triage_errors(monitoring, since_minutes=since, send_notification=False))
    typer.echo(report)


@app.command()
def health(
    config_path: Annotated[Optional[Path], typer.Option("--config", "-c")] = None,
) -> None:
    """Generate a daily health report."""
    from jamie.handlers.health_report import generate_health_report

    configure_logging()
    cfg = _get_config(config_path)
    monitoring = _get_monitoring_adapters(cfg)

    report = asyncio.run(generate_health_report(monitoring, send_notification=False))
    typer.echo(report)


@app.command()
def summary(
    pr_ref: Annotated[str, typer.Argument(help="PR URL or owner/repo#number")],
    config_path: Annotated[Optional[Path], typer.Option("--config", "-c")] = None,
) -> None:
    """Summarize a merged pull request."""
    from jamie.handlers.pr_summary import summarize_pr

    configure_logging()
    cfg = _get_config(config_path)
    repo, pr_number = _parse_pr_url(pr_ref)
    adapter = _get_source_adapters(cfg)[0]

    text = asyncio.run(summarize_pr(adapter, repo, pr_number, send_notification=False))
    typer.echo(text)


@app.command()
def init(
    path: Annotated[Optional[Path], typer.Argument(help="Project directory")] = None,
) -> None:
    """Set up Jamie for a project with an interactive wizard."""
    from jamie.setup_wizard import run_wizard

    run_wizard(path or Path.cwd())


@app.command()
def chat() -> None:
    """Interactive chat with Jamie (full context mode)."""
    typer.echo("Jamie Chat")
    typer.echo("=" * 40)
    typer.echo("Type your question or 'quit' to exit.\n")

    from jamie.config import get_config

    cfg = get_config()
    typer.echo(f"Model: {cfg.ai.model}")
    typer.echo()

    while True:
        try:
            user_input = typer.prompt("you")
        except (KeyboardInterrupt, EOFError):
            break

        if user_input.strip().lower() in ("quit", "exit", "q"):
            break

        from jamie.ai import ask

        try:
            response = asyncio.run(ask(user_input))
            typer.echo(f"\njamie: {response}\n")
        except Exception as e:
            typer.echo(f"\nError: {e}\n", err=True)

    typer.echo("Bye!")


def configure_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
