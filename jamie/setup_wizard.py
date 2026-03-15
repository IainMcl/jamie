"""Interactive setup wizard for configuring Jamie in a project."""

from __future__ import annotations

import os
from pathlib import Path

import typer
import yaml

# Available adapters per category with their required config fields
ADAPTERS = {
    "source_control": {
        "github": {
            "description": "GitHub (PRs, reviews, webhooks)",
            "fields": {
                "token": ("GitHub personal access token", "JAMIE_GITHUB_TOKEN"),
                "webhook_secret": ("Webhook secret (optional)", "JAMIE_GITHUB_WEBHOOK_SECRET"),
            },
            "extra_prompts": [
                ("watched_repos", "Repos to watch (comma-separated, e.g. org/repo1,org/repo2)"),
            ],
        },
    },
    "monitoring": {
        "sentry": {
            "description": "Sentry (error tracking)",
            "fields": {
                "auth_token": ("Sentry auth token", "JAMIE_SENTRY_AUTH_TOKEN"),
                "org": ("Sentry organization slug", None),
            },
            "extra_prompts": [
                ("projects", "Sentry projects (comma-separated)"),
            ],
        },
        "datadog": {
            "description": "Datadog (metrics & logs)",
            "fields": {
                "api_key": ("Datadog API key", "JAMIE_DATADOG_API_KEY"),
                "app_key": ("Datadog app key", "JAMIE_DATADOG_APP_KEY"),
            },
            "extra_prompts": [
                ("services", "Datadog services to monitor (comma-separated)"),
            ],
        },
    },
    "work_tracking": {
        "jira": {
            "description": "Jira (issue tracking)",
            "fields": {
                "base_url": ("Jira base URL (e.g. https://company.atlassian.net)", None),
                "email": ("Your Jira email", None),
                "api_token": ("Jira API token", "JAMIE_JIRA_API_TOKEN"),
                "project": ("Jira project key", None),
                "assignee": ("Your Jira username/email for assigned work", None),
            },
        },
    },
    "notification": {
        "terminal": {
            "description": "Terminal (print to stdout)",
            "fields": {},
        },
        "macos": {
            "description": "macOS notifications (Notification Center)",
            "fields": {},
        },
        "slack": {
            "description": "Slack (incoming webhook)",
            "fields": {
                "webhook_url": ("Slack webhook URL", "JAMIE_SLACK_WEBHOOK_URL"),
            },
            "extra_prompts": [
                ("channel", "Slack channel (e.g. #dev-notifications)"),
            ],
        },
        "github_comment": {
            "description": "GitHub comments (post to PR/issues)",
            "fields": {
                "token": ("GitHub token (reuses source control token if set)", "JAMIE_GITHUB_TOKEN"),
            },
        },
    },
}

SKILLS = [
    ("jamie-review", "AI code review for PRs"),
    ("jamie-comments", "Auto-handle PR review comments"),
    ("jamie-triage", "Triage production errors"),
    ("jamie-health", "Daily health reports"),
    ("jamie-deploy", "Monitor deployments"),
    ("jamie-summary", "Summarize merged PRs"),
    ("jamie-work", "Discover assigned work"),
    ("jamie-chat", "Interactive chat assistant"),
]


def _prompt_select_multiple(items: list[tuple[str, str]], prompt: str) -> list[str]:
    """Display numbered list and let user select multiple items."""
    typer.echo(f"\n{prompt}")
    for i, (key, desc) in enumerate(items, 1):
        typer.echo(f"  {i}. {desc} [{key}]")
    typer.echo(f"  0. None / Skip")
    typer.echo()

    selection = typer.prompt(
        "Select (comma-separated numbers, e.g. 1,3,4)", default="0"
    )

    if selection.strip() == "0":
        return []

    selected = []
    for part in selection.split(","):
        part = part.strip()
        if part.isdigit():
            idx = int(part) - 1
            if 0 <= idx < len(items):
                selected.append(items[idx][0])
    return selected


def _configure_adapter(name: str, adapter_info: dict) -> tuple[dict, dict]:
    """Prompt for adapter configuration. Returns (config_dict, env_vars)."""
    config = {"adapter": name}
    env_vars = {}

    for field_name, (description, env_var) in adapter_info.get("fields", {}).items():
        if env_var:
            # Use env var reference in config, collect actual value for .env
            config[field_name] = f"${{{env_var}}}"
            existing = os.environ.get(env_var, "")
            value = typer.prompt(f"  {description}", default=existing or "")
            if value:
                env_vars[env_var] = value
        else:
            value = typer.prompt(f"  {description}", default="")
            if value:
                config[field_name] = value

    for field_name, description in adapter_info.get("extra_prompts", []):
        value = typer.prompt(f"  {description}", default="")
        if value:
            config[field_name] = [v.strip() for v in value.split(",")]

    return config, env_vars


def run_wizard(project_path: Path) -> None:
    """Run the interactive setup wizard."""
    typer.echo("=" * 50)
    typer.echo("  Jamie Setup Wizard")
    typer.echo("=" * 50)
    typer.echo(f"\nProject: {project_path}")

    jamie_dir = Path.home() / ".jamie"
    jamie_dir.mkdir(exist_ok=True)

    config: dict = {
        "ai": {
            "model": "claude-sonnet-4-20250514",
            "api_key": "${JAMIE_ANTHROPIC_API_KEY}",
        },
    }
    all_env_vars: dict[str, str] = {}

    # AI model
    model = typer.prompt(
        "\nAI model",
        default="claude-sonnet-4-20250514",
    )
    config["ai"]["model"] = model

    api_key = typer.prompt("Anthropic API key", default=os.environ.get("JAMIE_ANTHROPIC_API_KEY", ""))
    if api_key:
        all_env_vars["JAMIE_ANTHROPIC_API_KEY"] = api_key

    # Source Control
    sc_items = [(k, v["description"]) for k, v in ADAPTERS["source_control"].items()]
    selected_sc = _prompt_select_multiple(sc_items, "Source Control adapters:")
    config["source_control"] = []
    for name in selected_sc:
        typer.echo(f"\n  Configuring {name}...")
        adapter_config, env = _configure_adapter(name, ADAPTERS["source_control"][name])
        config["source_control"].append(adapter_config)
        all_env_vars.update(env)

    # Monitoring
    mon_items = [(k, v["description"]) for k, v in ADAPTERS["monitoring"].items()]
    selected_mon = _prompt_select_multiple(mon_items, "Monitoring adapters:")
    config["monitoring"] = []
    for name in selected_mon:
        typer.echo(f"\n  Configuring {name}...")
        adapter_config, env = _configure_adapter(name, ADAPTERS["monitoring"][name])
        config["monitoring"].append(adapter_config)
        all_env_vars.update(env)

    # Work Tracking
    wt_items = [(k, v["description"]) for k, v in ADAPTERS["work_tracking"].items()]
    selected_wt = _prompt_select_multiple(wt_items, "Work Tracking adapters:")
    config["work_tracking"] = []
    for name in selected_wt:
        typer.echo(f"\n  Configuring {name}...")
        adapter_config, env = _configure_adapter(name, ADAPTERS["work_tracking"][name])
        config["work_tracking"].append(adapter_config)
        all_env_vars.update(env)

    # Notifications
    notif_items = [(k, v["description"]) for k, v in ADAPTERS["notification"].items()]
    selected_notif = _prompt_select_multiple(notif_items, "Notification channels:")
    config["notifications"] = {"channels": []}
    for name in selected_notif:
        if ADAPTERS["notification"][name].get("fields"):
            typer.echo(f"\n  Configuring {name}...")
            adapter_config, env = _configure_adapter(name, ADAPTERS["notification"][name])
            config["notifications"]["channels"].append(adapter_config)
            all_env_vars.update(env)
        else:
            config["notifications"]["channels"].append({"adapter": name})

    # Schedule
    typer.echo("\nSchedule (press Enter for defaults):")
    config["schedule"] = {
        "health_report_cron": typer.prompt("  Health report cron", default="0 9 * * *"),
        "work_check_cron": typer.prompt("  Work check cron", default="0 9 * * 1-5"),
        "monitoring_poll_interval_min": int(typer.prompt("  Monitor poll interval (min)", default="5")),
        "deploy_watch_duration_min": int(typer.prompt("  Deploy watch duration (min)", default="30")),
        "deploy_watch_interval_min": int(typer.prompt("  Deploy watch interval (min)", default="2")),
    }

    # Skills
    selected_skills = _prompt_select_multiple(SKILLS, "Skills to enable:")
    if not selected_skills:
        selected_skills = [s[0] for s in SKILLS]  # default: all

    # Write config
    config_path = jamie_dir / "config.yaml"
    config_path.write_text(yaml.dump(config, default_flow_style=False, sort_keys=False))
    typer.echo(f"\nConfig written to: {config_path}")

    # Write .env
    if all_env_vars:
        env_path = jamie_dir / ".env"
        lines = [f"{k}={v}" for k, v in all_env_vars.items()]
        env_path.write_text("\n".join(lines) + "\n")
        env_path.chmod(0o600)
        typer.echo(f"Secrets written to: {env_path}")

    # Symlink skills
    skills_source = Path(__file__).parent.parent / ".claude" / "skills"
    skills_target = Path.home() / ".claude" / "skills"
    skills_target.mkdir(parents=True, exist_ok=True)

    for skill_name in selected_skills:
        src = skills_source / skill_name
        dst = skills_target / skill_name
        if src.exists() and not dst.exists():
            dst.symlink_to(src)
            typer.echo(f"  Linked skill: {skill_name}")
        elif dst.exists():
            typer.echo(f"  Skill already linked: {skill_name}")

    typer.echo("\nDone! Jamie is configured for this project.")
    typer.echo("Run 'jamie status' to verify, or 'jamie serve' to start.")
