"""PR comment handler — detect, classify, and act on PR review comments."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from jamie.adapters.source_control.base import SourceControlAdapter
from jamie.ai import ask, load_prompt
from jamie.models import CommentAction, PRComment, Severity

logger = logging.getLogger(__name__)


@dataclass
class CommentResult:
    comment: PRComment
    action: CommentAction
    reasoning: str = ""
    reply: str | None = None
    fix_description: str | None = None
    commit_sha: str | None = None


@dataclass
class CommentsSummary:
    pr_id: int | str
    repo: str
    results: list[CommentResult] = field(default_factory=list)

    @property
    def fixed(self) -> list[CommentResult]:
        return [r for r in self.results if r.action == CommentAction.AUTO_FIX]

    @property
    def replied(self) -> list[CommentResult]:
        return [r for r in self.results if r.action == CommentAction.AUTO_REPLY]

    @property
    def flagged(self) -> list[CommentResult]:
        return [r for r in self.results if r.action == CommentAction.FLAG_HUMAN]

    @property
    def proposed(self) -> list[CommentResult]:
        return [r for r in self.results if r.action == CommentAction.PROPOSE_FIX]

    @property
    def skipped(self) -> list[CommentResult]:
        return [r for r in self.results if r.action == CommentAction.SKIP]

    def format_summary(self) -> str:
        lines = [f"PR #{self.pr_id}: {len(self.results)} comments processed"]
        for r in self.fixed:
            sha = r.commit_sha[:7] if r.commit_sha else "?"
            lines.append(f"  + Fixed: {_truncate(r.comment.body)} (commit {sha})")
        for r in self.replied:
            lines.append(f"  + Replied: {_truncate(r.comment.body)}")
        for r in self.flagged:
            lines.append(f"  ! Needs you: {_truncate(r.comment.body)}")
        for r in self.proposed:
            lines.append(f"  ? Proposed: {_truncate(r.comment.body)}")
        for r in self.skipped:
            lines.append(f"  - Skipped: {_truncate(r.comment.body)}")
        return "\n".join(lines)


def _truncate(text: str, max_len: int = 60) -> str:
    text = text.replace("\n", " ").strip()
    return text[:max_len] + "..." if len(text) > max_len else text


def _parse_ai_response(text: str) -> dict[str, Any]:
    text = text.strip()
    match = re.search(r"```(?:json)?\s*\n(.*?)\n```", text, re.DOTALL)
    if match:
        text = match.group(1)
    return json.loads(text)


async def _classify_comment(
    comment: PRComment,
    pr_title: str,
    pr_body: str,
) -> dict[str, Any]:
    """Send a comment to Claude for classification and action decision."""
    system_prompt = load_prompt("comment_handler")

    context_parts = [f"## PR: {pr_title}\n\n{pr_body or '(no description)'}"]
    context_parts.append(f"\n## Comment by {comment.author}:\n{comment.body}")

    if comment.diff_hunk:
        context_parts.append(f"\n## Diff context:\n```\n{comment.diff_hunk}\n```")
    if comment.path:
        context_parts.append(f"\n## File: {comment.path}")
        if comment.line:
            context_parts.append(f"Line: {comment.line}")

    user_prompt = "\n".join(context_parts)
    response = await ask(user_prompt, system=system_prompt, max_tokens=2048)
    return _parse_ai_response(response)


async def process_comment(
    adapter: SourceControlAdapter,
    repo: str,
    pr_id: int | str,
    comment: PRComment,
    pr_title: str = "",
    pr_body: str = "",
    *,
    auto_push: bool = True,
) -> CommentResult:
    """Process a single PR comment: classify and act on it."""
    logger.info("Processing comment #%s on PR #%s by %s", comment.id, pr_id, comment.author)

    try:
        decision = await _classify_comment(comment, pr_title, pr_body)
    except (json.JSONDecodeError, Exception) as e:
        logger.error("Failed to classify comment #%s: %s", comment.id, e)
        return CommentResult(
            comment=comment,
            action=CommentAction.FLAG_HUMAN,
            reasoning=f"Classification failed: {e}",
        )

    action_str = decision.get("action", "skip")
    try:
        action = CommentAction(action_str)
    except ValueError:
        action = CommentAction.SKIP

    result = CommentResult(
        comment=comment,
        action=action,
        reasoning=decision.get("reasoning", ""),
        reply=decision.get("reply"),
        fix_description=decision.get("fix", {}).get("description") if decision.get("fix") else None,
    )

    # Execute the action
    if action == CommentAction.AUTO_FIX and auto_push:
        fix = decision.get("fix")
        if fix and fix.get("file") and fix.get("replacement") is not None:
            try:
                branch = await adapter.get_pr_branch(repo, pr_id)
                sha = await adapter.push_commit(
                    repo,
                    branch,
                    {fix["file"]: fix["replacement"]},
                    f"Fix per review: {_truncate(comment.body, 50)}\n\nAddresses review comment #{comment.id}",
                )
                result.commit_sha = sha
                if result.reply:
                    result.reply = f"Fixed in {sha[:7]}. {result.reply}"
            except Exception:
                logger.exception("Failed to push fix for comment #%s", comment.id)
                result.action = CommentAction.FLAG_HUMAN
                result.reasoning += " (push failed, flagging for human)"

    # Post the reply
    if result.reply and action != CommentAction.SKIP:
        try:
            await adapter.reply_to_comment(repo, pr_id, comment.id, result.reply)
        except Exception:
            logger.exception("Failed to reply to comment #%s", comment.id)

    return result


async def handle_pr_comments(
    adapter: SourceControlAdapter,
    repo: str,
    pr_id: int | str,
    *,
    since: datetime | None = None,
    auto_push: bool = True,
    exclude_authors: set[str] | None = None,
) -> CommentsSummary:
    """Process all new comments on a PR.

    Args:
        adapter: Source control adapter.
        repo: Repository in "owner/repo" format.
        pr_id: Pull request number.
        since: Only process comments after this time.
        auto_push: Whether to push auto-fixes.
        exclude_authors: Skip comments from these authors (e.g., bot accounts).
    """
    logger.info("Handling comments on PR #%s in %s (since=%s)", pr_id, repo, since)

    pr = await adapter.get_pr(repo, pr_id)
    comments = await adapter.get_pr_comments(repo, pr_id, since=since)

    # Filter out excluded authors and replies (only process top-level comments)
    exclude = exclude_authors or set()
    comments = [
        c for c in comments
        if c.author not in exclude and c.in_reply_to_id is None
    ]

    if not comments:
        logger.info("No new comments to process on PR #%s", pr_id)
        return CommentsSummary(pr_id=pr_id, repo=repo)

    logger.info("Processing %d comments on PR #%s", len(comments), pr_id)

    summary = CommentsSummary(pr_id=pr_id, repo=repo)
    for comment in comments:
        result = await process_comment(
            adapter,
            repo,
            pr_id,
            comment,
            pr_title=pr.title,
            pr_body=pr.body,
            auto_push=auto_push,
        )
        summary.results.append(result)

    return summary
