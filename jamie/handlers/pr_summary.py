"""PR summary handler — generates summaries for merged PRs."""

from __future__ import annotations

import logging

from jamie.adapters.source_control.base import SourceControlAdapter
from jamie.ai import ask, load_prompt
from jamie.models import Severity
from jamie.notify import notify

logger = logging.getLogger(__name__)


async def summarize_pr(
    adapter: SourceControlAdapter,
    repo: str,
    pr_id: int | str,
    *,
    send_notification: bool = True,
) -> str:
    """Generate a summary for a merged PR.

    Args:
        adapter: Source control adapter.
        repo: Repository in "owner/repo" format.
        pr_id: Pull request number.
        send_notification: Whether to send via notification channels.

    Returns:
        The generated summary text.
    """
    logger.info("Summarizing PR #%s in %s", pr_id, repo)

    pr = await adapter.get_pr(repo, pr_id)
    diff = await adapter.get_pr_diff(repo, pr_id)

    system_prompt = load_prompt("summarize")
    user_prompt = f"""## PR: {pr.title}

### Description
{pr.body or "(no description)"}

### Diff
```diff
{diff}
```"""

    summary = await ask(user_prompt, system=system_prompt, max_tokens=2048)

    if send_notification:
        await notify(
            summary,
            title=f"PR #{pr_id} merged: {pr.title}",
            url=pr.url,
            severity=Severity.INFO,
        )

    return summary
