"""Tests for configuration loading."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from jamie.config import JamieConfig, _resolve_env_vars, load_config, reset_config


def test_resolve_env_vars_string(monkeypatch):
    monkeypatch.setenv("MY_TOKEN", "secret123")
    assert _resolve_env_vars("${MY_TOKEN}") == "secret123"


def test_resolve_env_vars_missing():
    result = _resolve_env_vars("${DEFINITELY_NOT_SET_12345}")
    assert result == "${DEFINITELY_NOT_SET_12345}"


def test_resolve_env_vars_nested(monkeypatch):
    monkeypatch.setenv("A", "hello")
    data = {"key": "${A}", "nested": {"deep": "${A}"}, "list": ["${A}", "plain"]}
    resolved = _resolve_env_vars(data)
    assert resolved == {"key": "hello", "nested": {"deep": "hello"}, "list": ["hello", "plain"]}


def test_load_config_missing_file():
    config = load_config(Path("/nonexistent/config.yaml"))
    assert isinstance(config, JamieConfig)
    assert config.ai.model == "claude-sonnet-4-20250514"


def test_load_config_from_yaml(tmp_path, monkeypatch):
    monkeypatch.setenv("TEST_KEY", "sk-test")
    config_file = tmp_path / "config.yaml"
    config_file.write_text(
        """
ai:
  model: claude-opus-4-20250514
  api_key: ${TEST_KEY}

source_control:
  - adapter: github
    token: ghp_test

notifications:
  channels:
    - adapter: terminal

schedule:
  monitoring_poll_interval_min: 10
"""
    )
    config = load_config(config_file)
    assert config.ai.model == "claude-opus-4-20250514"
    assert config.ai.api_key == "sk-test"
    assert len(config.source_control) == 1
    assert config.source_control[0]["adapter"] == "github"
    assert config.schedule.monitoring_poll_interval_min == 10


def test_reset_config():
    reset_config()
    # Should not raise
