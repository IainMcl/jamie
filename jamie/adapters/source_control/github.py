"""GitHub source control adapter."""

from __future__ import annotations

import hashlib
import hmac
import logging
from datetime import datetime
from typing import Any

import httpx

from jamie.adapters.source_control.base import SourceControlAdapter
from jamie.models import Deployment, PRComment, PRState, PullRequest, Review, ReviewComment
from jamie.registry import AdapterRegistry

logger = logging.getLogger(__name__)

API_BASE = "https://api.github.com"


def _parse_pr(data: dict, repo: str) -> PullRequest:
    state = PRState.MERGED if data.get("merged") else PRState(data["state"])
    return PullRequest(
        id=data["number"],
        title=data["title"],
        body=data.get("body") or "",
        state=state,
        author=data["user"]["login"],
        branch=data["head"]["ref"],
        base_branch=data["base"]["ref"],
        url=data["html_url"],
        repo=repo,
        created_at=data.get("created_at"),
        updated_at=data.get("updated_at"),
    )


def _parse_comment(data: dict, pr_id: int | str) -> PRComment:
    return PRComment(
        id=data["id"],
        pr_id=pr_id,
        author=data["user"]["login"],
        body=data.get("body") or "",
        path=data.get("path"),
        line=data.get("line") or data.get("original_line"),
        diff_hunk=data.get("diff_hunk"),
        created_at=data.get("created_at"),
        in_reply_to_id=data.get("in_reply_to_id"),
    )


@AdapterRegistry.register("source_control", "github")
class GitHubAdapter(SourceControlAdapter):
    """GitHub API adapter using httpx."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.token = config["token"]
        self.webhook_secret = config.get("webhook_secret", "")
        self.watched_repos: list[str] = config.get("watched_repos", [])
        self._client: httpx.AsyncClient | None = None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=API_BASE,
                headers={
                    "Authorization": f"Bearer {self.token}",
                    "Accept": "application/vnd.github.v3+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
                timeout=30.0,
            )
        return self._client

    async def _request(self, method: str, path: str, **kwargs) -> Any:
        resp = await self.client.request(method, path, **kwargs)
        resp.raise_for_status()
        return resp.json() if resp.content else None

    async def _request_text(self, method: str, path: str, **kwargs) -> str:
        resp = await self.client.request(method, path, **kwargs)
        resp.raise_for_status()
        return resp.text

    def verify_webhook_signature(self, payload: bytes, signature: str) -> bool:
        if not self.webhook_secret:
            return True
        expected = hmac.new(
            self.webhook_secret.encode(), payload, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(f"sha256={expected}", signature)

    async def get_pr(self, repo: str, pr_id: int | str) -> PullRequest:
        data = await self._request("GET", f"/repos/{repo}/pulls/{pr_id}")
        return _parse_pr(data, repo)

    async def get_pr_diff(self, repo: str, pr_id: int | str) -> str:
        resp = await self.client.get(
            f"/repos/{repo}/pulls/{pr_id}",
            headers={"Accept": "application/vnd.github.v3.diff"},
        )
        resp.raise_for_status()
        return resp.text

    async def post_review(
        self, repo: str, pr_id: int | str, review: Review
    ) -> None:
        body: dict[str, Any] = {
            "body": review.summary,
            "event": "APPROVE" if review.approved else "COMMENT",
        }
        if review.comments:
            body["comments"] = [
                {
                    "path": c.path,
                    "line": c.line,
                    "body": c.body,
                }
                for c in review.comments
                if c.line is not None
            ]
        await self._request("POST", f"/repos/{repo}/pulls/{pr_id}/reviews", json=body)

    async def list_prs(
        self, repo: str, state: str = "open", author: str | None = None
    ) -> list[PullRequest]:
        params: dict[str, str] = {"state": state, "per_page": "100"}
        data = await self._request("GET", f"/repos/{repo}/pulls", params=params)
        prs = [_parse_pr(item, repo) for item in data]
        if author:
            prs = [pr for pr in prs if pr.author == author]
        return prs

    async def get_deployments(
        self, repo: str, environment: str | None = None
    ) -> list[Deployment]:
        params: dict[str, str] = {"per_page": "20"}
        if environment:
            params["environment"] = environment
        data = await self._request("GET", f"/repos/{repo}/deployments", params=params)
        deployments = []
        for d in data:
            deployments.append(
                Deployment(
                    id=d["id"],
                    repo=repo,
                    environment=d.get("environment", ""),
                    ref=d.get("ref", ""),
                    sha=d.get("sha", ""),
                    status=d.get("task", ""),
                    created_at=d.get("created_at"),
                    url=d.get("url", ""),
                )
            )
        return deployments

    async def get_pr_comments(
        self, repo: str, pr_id: int | str, since: datetime | None = None
    ) -> list[PRComment]:
        params: dict[str, str] = {"per_page": "100"}
        if since:
            params["since"] = since.isoformat()

        # Fetch both review comments and issue comments
        review_comments = await self._request(
            "GET", f"/repos/{repo}/pulls/{pr_id}/comments", params=params
        )
        issue_comments = await self._request(
            "GET", f"/repos/{repo}/issues/{pr_id}/comments", params=params
        )

        comments = [_parse_comment(c, pr_id) for c in review_comments]
        comments.extend(_parse_comment(c, pr_id) for c in issue_comments)
        comments.sort(key=lambda c: c.created_at or datetime.min)
        return comments

    async def reply_to_comment(
        self, repo: str, pr_id: int | str, comment_id: int | str, body: str
    ) -> None:
        await self._request(
            "POST",
            f"/repos/{repo}/pulls/{pr_id}/comments",
            json={"body": body, "in_reply_to": int(comment_id)},
        )

    async def get_pr_branch(self, repo: str, pr_id: int | str) -> str:
        pr = await self.get_pr(repo, pr_id)
        return pr.branch

    async def push_commit(
        self,
        repo: str,
        branch: str,
        changes: dict[str, str],
        message: str,
    ) -> str:
        # Get the current branch ref
        ref_data = await self._request("GET", f"/repos/{repo}/git/ref/heads/{branch}")
        current_sha = ref_data["object"]["sha"]

        # Get the current commit's tree
        commit_data = await self._request("GET", f"/repos/{repo}/git/commits/{current_sha}")
        base_tree_sha = commit_data["tree"]["sha"]

        # Create blobs for each changed file
        tree_items = []
        for path, content in changes.items():
            blob = await self._request(
                "POST",
                f"/repos/{repo}/git/blobs",
                json={"content": content, "encoding": "utf-8"},
            )
            tree_items.append({
                "path": path,
                "mode": "100644",
                "type": "blob",
                "sha": blob["sha"],
            })

        # Create a new tree
        tree = await self._request(
            "POST",
            f"/repos/{repo}/git/trees",
            json={"base_tree": base_tree_sha, "tree": tree_items},
        )

        # Create a new commit
        new_commit = await self._request(
            "POST",
            f"/repos/{repo}/git/commits",
            json={
                "message": message,
                "tree": tree["sha"],
                "parents": [current_sha],
            },
        )

        # Update the branch ref
        await self._request(
            "PATCH",
            f"/repos/{repo}/git/refs/heads/{branch}",
            json={"sha": new_commit["sha"]},
        )

        return new_commit["sha"]
