"""Tests for the PR review handler."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from jamie.handlers.pr_review import _parse_review_response, review_pr
from jamie.models import PRState, PullRequest, Severity


def test_parse_review_response_plain_json():
    text = '{"summary": "Looks good", "approved": true, "comments": []}'
    result = _parse_review_response(text)
    assert result["approved"] is True


def test_parse_review_response_with_fences():
    text = """Here's my review:

```json
{
  "summary": "Found issues",
  "approved": false,
  "comments": [
    {"path": "main.py", "line": 10, "severity": "error", "body": "Bug here"}
  ]
}
```"""
    result = _parse_review_response(text)
    assert not result["approved"]
    assert len(result["comments"]) == 1


@pytest.mark.asyncio
async def test_review_pr_success():
    mock_adapter = AsyncMock()
    mock_adapter.get_pr.return_value = PullRequest(
        id=1, title="Test PR", body="Does stuff", state=PRState.OPEN, repo="org/repo"
    )
    mock_adapter.get_pr_diff.return_value = "diff --git a/file.py b/file.py\n+print('hello')"

    ai_response = """{
        "summary": "LGTM",
        "approved": true,
        "comments": []
    }"""

    with patch("jamie.handlers.pr_review.ask", new_callable=AsyncMock, return_value=ai_response):
        result = await review_pr(mock_adapter, "org/repo", 1, post_review=False)

    assert result.approved is True
    assert result.summary == "LGTM"
    assert len(result.comments) == 0


@pytest.mark.asyncio
async def test_review_pr_with_comments():
    mock_adapter = AsyncMock()
    mock_adapter.get_pr.return_value = PullRequest(
        id=2, title="Add feature", body="", state=PRState.OPEN, repo="org/repo"
    )
    mock_adapter.get_pr_diff.return_value = "diff content"

    ai_response = """{
        "summary": "Found a bug",
        "approved": false,
        "comments": [
            {"path": "api.py", "line": 42, "severity": "error", "body": "Null check missing"}
        ]
    }"""

    with patch("jamie.handlers.pr_review.ask", new_callable=AsyncMock, return_value=ai_response):
        result = await review_pr(mock_adapter, "org/repo", 2, post_review=False)

    assert not result.approved
    assert len(result.comments) == 1
    assert result.comments[0].severity == Severity.ERROR
    assert result.comments[0].path == "api.py"


@pytest.mark.asyncio
async def test_review_pr_bad_ai_response():
    mock_adapter = AsyncMock()
    mock_adapter.get_pr.return_value = PullRequest(
        id=3, title="Bad PR", body="", state=PRState.OPEN, repo="org/repo"
    )
    mock_adapter.get_pr_diff.return_value = "diff"

    with patch("jamie.handlers.pr_review.ask", new_callable=AsyncMock, return_value="not json"):
        result = await review_pr(mock_adapter, "org/repo", 3, post_review=False)

    assert not result.approved
    assert "failed" in result.summary.lower()
