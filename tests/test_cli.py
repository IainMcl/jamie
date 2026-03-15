"""Tests for CLI argument parsing."""

from __future__ import annotations

import pytest
import typer

from jamie.cli import _parse_pr_url


def test_parse_full_url():
    repo, num = _parse_pr_url("https://github.com/org/repo/pull/42")
    assert repo == "org/repo"
    assert num == 42


def test_parse_shorthand():
    repo, num = _parse_pr_url("org/repo#123")
    assert repo == "org/repo"
    assert num == 123


def test_parse_space_separated():
    repo, num = _parse_pr_url("org/repo 99")
    assert repo == "org/repo"
    assert num == 99


def test_parse_invalid():
    with pytest.raises(typer.BadParameter):
        _parse_pr_url("garbage")
