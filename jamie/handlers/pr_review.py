"""PR review handler — fetches diff, sends to Claude, posts review."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from jamie.adapters.source_control.base import SourceControlAdapter
from jamie.ai import ask, load_prompt
from jamie.models import Review, ReviewComment, Severity

logger = logging.getLogger(__name__)


def _parse_review_response(text: str) -> dict[str, Any]:
    """Extract JSON from Claude's response, handling markdown fences."""
    # Strip markdown code fences if present
    text = text.strip()
    match = re.search(r"```(?:json)?\s*\n(.*?)\n```", text, re.DOTALL)
    if match:
        text = match.group(1)
    return json.loads(text)


async def review_pr(
    adapter: SourceControlAdapter,
    repo: str,
    pr_id: int | str,
    *,
    post_review: bool = True,
) -> Review:
    """Review a pull request using AI.

    Args:
        adapter: Source control adapter to use.
        repo: Repository in "owner/repo" format.
        pr_id: Pull request number/ID.
        post_review: Whether to post the review back to the PR.

    Returns:
        The generated Review object.
    """
    logger.info("Reviewing PR #%s in %s", pr_id, repo)

    # Fetch PR details and diff
    pr = await adapter.get_pr(repo, pr_id)
    diff = await adapter.get_pr_diff(repo, pr_id)

    # Build the prompt
    system_prompt = load_prompt("review")
    user_prompt = f"""## PR: {pr.title}

### Description
{pr.body or "(no description)"}

### Diff
```diff
{diff}
```"""

    # Ask Claude
    response_text = await ask(user_prompt, system=system_prompt, max_tokens=4096)

    # Parse the response
    try:
        result = _parse_review_response(response_text)
    except (json.JSONDecodeError, KeyError) as e:
        logger.error("Failed to parse review response: %s\nResponse: %s", e, response_text)
        return Review(
            pr_id=pr_id,
            summary=f"Review failed: could not parse AI response.\n\nRaw response:\n{response_text}",
            approved=False,
        )

    # Build the Review model
    comments = []
    for c in result.get("comments", []):
        severity_str = c.get("severity", "warning").lower()
        try:
            severity = Severity(severity_str)
        except ValueError:
            severity = Severity.WARNING

        comments.append(
            ReviewComment(
                path=c["path"],
                line=c.get("line"),
                body=c["body"],
                severity=severity,
            )
        )

    review = Review(
        pr_id=pr_id,
        summary=result.get("summary", ""),
        approved=result.get("approved", False),
        comments=comments,
    )

    # Post the review
    if post_review:
        try:
            await adapter.post_review(repo, pr_id, review)
            logger.info(
                "Posted review on PR #%s: %s, %d comments",
                pr_id,
                "approved" if review.approved else "changes requested",
                len(review.comments),
            )
        except Exception:
            logger.exception("Failed to post review on PR #%s", pr_id)

    return review
