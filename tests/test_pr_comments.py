"""Tests for the PR comment handler."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from jamie.handlers.pr_comments import (
    CommentAction,
    CommentResult,
    CommentsSummary,
    _truncate,
    handle_pr_comments,
    process_comment,
)
from jamie.models import PRComment, PRState, PullRequest


def test_truncate():
    assert _truncate("short") == "short"
    assert _truncate("x" * 100, 10) == "x" * 10 + "..."
    assert _truncate("line1\nline2") == "line1 line2"


def test_comments_summary_groups():
    summary = CommentsSummary(pr_id=1, repo="org/repo")
    summary.results = [
        CommentResult(
            comment=PRComment(id=1, pr_id=1, body="fix typo"),
            action=CommentAction.AUTO_FIX,
            commit_sha="abc1234567",
        ),
        CommentResult(
            comment=PRComment(id=2, pr_id=1, body="why?"),
            action=CommentAction.AUTO_REPLY,
        ),
        CommentResult(
            comment=PRComment(id=3, pr_id=1, body="redesign this"),
            action=CommentAction.FLAG_HUMAN,
        ),
        CommentResult(
            comment=PRComment(id=4, pr_id=1, body="LGTM"),
            action=CommentAction.SKIP,
        ),
    ]
    assert len(summary.fixed) == 1
    assert len(summary.replied) == 1
    assert len(summary.flagged) == 1
    assert len(summary.skipped) == 1


def test_format_summary():
    summary = CommentsSummary(pr_id=42, repo="org/repo")
    summary.results = [
        CommentResult(
            comment=PRComment(id=1, pr_id=42, body="rename getData"),
            action=CommentAction.AUTO_FIX,
            commit_sha="abc1234",
        ),
    ]
    text = summary.format_summary()
    assert "PR #42" in text
    assert "Fixed" in text
    assert "abc1234" in text


@pytest.mark.asyncio
async def test_process_comment_auto_reply():
    mock_adapter = AsyncMock()
    comment = PRComment(id=10, pr_id=1, author="reviewer", body="Why use a map here?")

    ai_response = '{"type": "question", "action": "auto_reply", "reasoning": "Question about code", "reply": "Maps have O(1) lookup"}'

    with patch("jamie.handlers.pr_comments.ask", new_callable=AsyncMock, return_value=ai_response):
        result = await process_comment(
            mock_adapter, "org/repo", 1, comment, pr_title="Add feature", auto_push=False
        )

    assert result.action == CommentAction.AUTO_REPLY
    assert result.reply == "Maps have O(1) lookup"
    mock_adapter.reply_to_comment.assert_called_once()


@pytest.mark.asyncio
async def test_process_comment_skip():
    mock_adapter = AsyncMock()
    comment = PRComment(id=11, pr_id=1, author="reviewer", body="LGTM!")

    ai_response = '{"type": "praise", "action": "skip", "reasoning": "Praise", "reply": null}'

    with patch("jamie.handlers.pr_comments.ask", new_callable=AsyncMock, return_value=ai_response):
        result = await process_comment(
            mock_adapter, "org/repo", 1, comment, pr_title="PR", auto_push=False
        )

    assert result.action == CommentAction.SKIP
    mock_adapter.reply_to_comment.assert_not_called()


@pytest.mark.asyncio
async def test_handle_pr_comments_filters_replies():
    mock_adapter = AsyncMock()
    mock_adapter.get_pr.return_value = PullRequest(
        id=1, title="Test", body="", state=PRState.OPEN
    )
    mock_adapter.get_pr_comments.return_value = [
        PRComment(id=1, pr_id=1, author="reviewer", body="Fix this", in_reply_to_id=None),
        PRComment(id=2, pr_id=1, author="bot", body="Done", in_reply_to_id=1),
    ]

    ai_response = '{"type": "actionable", "action": "flag_human", "reasoning": "Complex", "reply": "Flagged"}'

    with patch("jamie.handlers.pr_comments.ask", new_callable=AsyncMock, return_value=ai_response):
        summary = await handle_pr_comments(mock_adapter, "org/repo", 1, auto_push=False)

    # Only the top-level comment should be processed (reply is filtered out)
    assert len(summary.results) == 1


@pytest.mark.asyncio
async def test_handle_pr_comments_excludes_authors():
    mock_adapter = AsyncMock()
    mock_adapter.get_pr.return_value = PullRequest(
        id=1, title="Test", body="", state=PRState.OPEN
    )
    mock_adapter.get_pr_comments.return_value = [
        PRComment(id=1, pr_id=1, author="bot", body="Auto-generated"),
        PRComment(id=2, pr_id=1, author="human", body="Real comment"),
    ]

    ai_response = '{"type": "actionable", "action": "skip", "reasoning": "Ok", "reply": null}'

    with patch("jamie.handlers.pr_comments.ask", new_callable=AsyncMock, return_value=ai_response):
        summary = await handle_pr_comments(
            mock_adapter, "org/repo", 1, auto_push=False, exclude_authors={"bot"}
        )

    assert len(summary.results) == 1
    assert summary.results[0].comment.author == "human"
