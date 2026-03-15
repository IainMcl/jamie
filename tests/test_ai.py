"""Tests for the AI module."""

from __future__ import annotations

import pytest

from jamie.ai import load_prompt


def test_load_prompt_review():
    prompt = load_prompt("review")
    assert "paranoid" in prompt.lower()
    assert "JSON" in prompt


def test_load_prompt_missing():
    with pytest.raises(FileNotFoundError):
        load_prompt("nonexistent_prompt_xyz")
