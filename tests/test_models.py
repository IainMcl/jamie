"""Tests for Pydantic models."""

from __future__ import annotations

from jamie.models import (
    CommentAction,
    Notification,
    PRComment,
    PullRequest,
    PRState,
    Review,
    ReviewComment,
    Severity,
    Ticket,
    TicketStatus,
)


def test_pull_request_defaults():
    pr = PullRequest(id=1, title="Test PR")
    assert pr.state == PRState.OPEN
    assert pr.body == ""


def test_review_with_comments():
    review = Review(
        pr_id=42,
        summary="Looks good overall",
        approved=True,
        comments=[
            ReviewComment(path="main.py", line=10, body="Typo here"),
        ],
    )
    assert len(review.comments) == 1
    assert review.comments[0].severity == Severity.WARNING


def test_pr_comment():
    comment = PRComment(id=1, pr_id=42, body="Please rename this", path="api.py", line=5)
    assert not comment.is_resolved


def test_ticket():
    ticket = Ticket(id="PROJ-123", title="Fix auth timeout", status=TicketStatus.IN_PROGRESS)
    assert ticket.priority == ""
    assert ticket.labels == []


def test_notification():
    n = Notification(message="Deploy successful", severity=Severity.INFO)
    assert n.channel is None


def test_comment_action_values():
    assert CommentAction.AUTO_FIX == "auto_fix"
    assert CommentAction.SKIP == "skip"
