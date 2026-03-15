"""Configuration loader with YAML parsing and environment variable resolution."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

_ENV_VAR_PATTERN = re.compile(r"\$\{([^}]+)\}")

DEFAULT_CONFIG_PATHS = [
    Path.home() / ".jamie" / "config.yaml",
    Path("config.yaml"),
]


def _resolve_env_vars(value: Any) -> Any:
    """Recursively resolve ${ENV_VAR} references in config values."""
    if isinstance(value, str):
        def _replace(match: re.Match) -> str:
            var_name = match.group(1)
            env_val = os.environ.get(var_name)
            if env_val is None:
                return match.group(0)  # leave unresolved
            return env_val

        return _ENV_VAR_PATTERN.sub(_replace, value)
    if isinstance(value, dict):
        return {k: _resolve_env_vars(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve_env_vars(item) for item in value]
    return value


class AIConfig(BaseModel):
    model: str = "claude-sonnet-4-20250514"
    api_key: str = ""


class ScheduleConfig(BaseModel):
    health_report_cron: str = "0 9 * * *"
    work_check_cron: str = "0 9 * * 1-5"
    monitoring_poll_interval_min: int = 5
    deploy_watch_duration_min: int = 30
    deploy_watch_interval_min: int = 2


class NotificationsConfig(BaseModel):
    channels: list[dict[str, Any]] = Field(default_factory=list)


class BeadsConfig(BaseModel):
    dev_db: str = "jamie-dev"
    ops_db: str = "jamie-ops"


class JamieConfig(BaseModel):
    ai: AIConfig = Field(default_factory=AIConfig)
    source_control: list[dict[str, Any]] = Field(default_factory=list)
    monitoring: list[dict[str, Any]] = Field(default_factory=list)
    work_tracking: list[dict[str, Any]] = Field(default_factory=list)
    notifications: NotificationsConfig = Field(default_factory=NotificationsConfig)
    schedule: ScheduleConfig = Field(default_factory=ScheduleConfig)
    beads: BeadsConfig = Field(default_factory=BeadsConfig)


def load_config(path: Path | None = None) -> JamieConfig:
    """Load and return the Jamie configuration.

    Searches DEFAULT_CONFIG_PATHS if no explicit path is given.
    Loads .env from the same directory as the config file.
    """
    if path is not None:
        config_path = path
    else:
        config_path = None
        for candidate in DEFAULT_CONFIG_PATHS:
            if candidate.exists():
                config_path = candidate
                break

    if config_path is None or not config_path.exists():
        return JamieConfig()

    # Load .env from config directory
    env_path = config_path.parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)

    raw = yaml.safe_load(config_path.read_text()) or {}
    resolved = _resolve_env_vars(raw)
    return JamieConfig.model_validate(resolved)


# Module-level singleton, lazily loaded
_config: JamieConfig | None = None


def get_config() -> JamieConfig:
    """Return the global config singleton, loading it on first call."""
    global _config
    if _config is None:
        _config = load_config()
    return _config


def reset_config() -> None:
    """Reset the config singleton (useful for testing)."""
    global _config
    _config = None
