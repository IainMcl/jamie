"""Abstract base class for source control adapters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from jamie.models import Deployment, PRComment, PullRequest, Review


class SourceControlAdapter(ABC):
    """Interface for source control integrations (GitHub, GitLab, etc.)."""

    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config

    @abstractmethod
    async def get_pr(self, repo: str, pr_id: int | str) -> PullRequest:
        """Fetch a single pull request."""

    @abstractmethod
    async def get_pr_diff(self, repo: str, pr_id: int | str) -> str:
        """Fetch the diff for a pull request."""

    @abstractmethod
    async def post_review(
        self, repo: str, pr_id: int | str, review: Review
    ) -> None:
        """Post a review with comments on a pull request."""

    @abstractmethod
    async def list_prs(
        self, repo: str, state: str = "open", author: str | None = None
    ) -> list[PullRequest]:
        """List pull requests matching filters."""

    @abstractmethod
    async def get_deployments(
        self, repo: str, environment: str | None = None
    ) -> list[Deployment]:
        """Fetch recent deployments."""

    @abstractmethod
    async def get_pr_comments(
        self, repo: str, pr_id: int | str, since: datetime | None = None
    ) -> list[PRComment]:
        """Fetch comments on a pull request."""

    @abstractmethod
    async def reply_to_comment(
        self, repo: str, pr_id: int | str, comment_id: int | str, body: str
    ) -> None:
        """Reply to a specific comment on a pull request."""

    @abstractmethod
    async def get_pr_branch(self, repo: str, pr_id: int | str) -> str:
        """Get the branch name for a pull request."""

    @abstractmethod
    async def push_commit(
        self,
        repo: str,
        branch: str,
        changes: dict[str, str],
        message: str,
    ) -> str:
        """Push a commit with file changes. Returns the commit SHA."""
