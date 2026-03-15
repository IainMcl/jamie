"""Tests for the FastAPI server."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from jamie.server import app


@pytest.fixture
def client():
    return TestClient(app)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "version" in data


def test_github_webhook_pr_opened(client):
    """Test webhook dispatch for a PR opened event."""
    response = client.post(
        "/webhooks/github",
        json={
            "action": "opened",
            "pull_request": {"number": 1},
            "repository": {"full_name": "org/repo"},
        },
        headers={"X-GitHub-Event": "pull_request"},
    )
    # Handler runs but no adapter is configured, so it completes without reviewing
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "received"
    assert data["event"] == "pull_request"


def test_github_webhook_unhandled_event(client):
    """Events with no registered handler return 200."""
    response = client.post(
        "/webhooks/github",
        json={"action": "deleted"},
        headers={"X-GitHub-Event": "project"},
    )
    assert response.status_code == 200
