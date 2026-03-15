"""Tests for notification adapters."""

from __future__ import annotations

import pytest

from jamie.adapters.notification.terminal import TerminalAdapter
from jamie.models import Notification, Severity
from jamie.registry import AdapterRegistry


@pytest.mark.asyncio
async def test_terminal_send(capsys):
    adapter = TerminalAdapter({})
    await adapter.send(Notification(message="Deploy done", severity=Severity.INFO))
    captured = capsys.readouterr()
    assert "[INFO] Deploy done" in captured.out


@pytest.mark.asyncio
async def test_terminal_send_with_title(capsys):
    adapter = TerminalAdapter({})
    await adapter.send(
        Notification(
            message="Error rate up",
            severity=Severity.ERROR,
            title="Alert",
            url="https://example.com",
        )
    )
    captured = capsys.readouterr()
    assert "[ERROR]" in captured.out
    assert "Alert" in captured.out
    assert "https://example.com" in captured.out


def test_terminal_registration():
    AdapterRegistry.discover_adapters()
    cls = AdapterRegistry.get_class("notification", "terminal")
    assert cls is TerminalAdapter


def test_macos_registration():
    AdapterRegistry.discover_adapters()
    cls = AdapterRegistry.get_class("notification", "macos")
    assert cls is not None
