"""Tests for the GitHub source control adapter."""

from __future__ import annotations

import pytest

from jamie.adapters.source_control.github import GitHubAdapter
from jamie.models import PRState
from jamie.registry import AdapterRegistry


@pytest.fixture
def adapter():
    return GitHubAdapter({"token": "fake-token", "watched_repos": ["org/repo"]})


def test_registration():
    AdapterRegistry.discover_adapters()
    cls = AdapterRegistry.get_class("source_control", "github")
    assert cls is GitHubAdapter


def test_init(adapter):
    assert adapter.token == "fake-token"
    assert adapter.watched_repos == ["org/repo"]


def test_verify_webhook_no_secret():
    adapter = GitHubAdapter({"token": "t"})
    assert adapter.verify_webhook_signature(b"anything", "sha256=whatever")


def test_verify_webhook_with_secret():
    adapter = GitHubAdapter({"token": "t", "webhook_secret": "mysecret"})
    import hashlib
    import hmac

    payload = b'{"test": true}'
    sig = hmac.new(b"mysecret", payload, hashlib.sha256).hexdigest()
    assert adapter.verify_webhook_signature(payload, f"sha256={sig}")
    assert not adapter.verify_webhook_signature(payload, "sha256=wrong")
