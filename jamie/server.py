"""FastAPI webhook server for Jamie."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

app = FastAPI(title="Jamie", version="0.1.0")

# Webhook event handlers keyed by (event_type, action) or just (event_type,)
_handlers: dict[tuple[str, ...], Any] = {}


def on_webhook(event_type: str, action: str | None = None):
    """Decorator to register a webhook event handler.

    Usage:
        @on_webhook("pull_request", "opened")
        async def handle_pr_opened(payload: dict): ...
    """
    key = (event_type, action) if action else (event_type,)

    def wrapper(func):
        _handlers[key] = func
        return func

    return wrapper


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "version": "0.1.0"}


@app.post("/webhooks/github")
async def github_webhook(request: Request) -> JSONResponse:
    """Receive and dispatch GitHub webhook events."""
    event_type = request.headers.get("X-GitHub-Event", "unknown")
    body = await request.json()
    action = body.get("action", "")

    logger.info("Received GitHub webhook: %s (action=%s)", event_type, action)

    # Try specific (event, action) handler first, then generic (event,) handler
    handler = _handlers.get((event_type, action)) or _handlers.get((event_type,))

    if handler:
        try:
            await handler(body)
        except Exception:
            logger.exception("Error handling webhook %s/%s", event_type, action)
            return JSONResponse(
                {"status": "error", "event": event_type}, status_code=500
            )
    else:
        logger.debug("No handler for %s/%s", event_type, action)

    return JSONResponse({"status": "received", "event": event_type})


# --- Webhook handlers ---


@on_webhook("pull_request", "opened")
@on_webhook("pull_request", "synchronize")
async def handle_pr_for_review(payload: dict) -> None:
    """Auto-review new or updated PRs on watched repos."""
    from jamie.config import get_config
    from jamie.handlers.pr_review import review_pr
    from jamie.registry import AdapterRegistry

    repo = payload["repository"]["full_name"]
    pr_number = payload["pull_request"]["number"]

    config = get_config()
    adapters = AdapterRegistry.instantiate_from_config("source_control", config.source_control)

    for adapter in adapters:
        if repo in getattr(adapter, "watched_repos", []):
            logger.info("Auto-reviewing PR #%s in %s", pr_number, repo)
            await review_pr(adapter, repo, pr_number)
            break


@on_webhook("pull_request_review_comment", "created")
@on_webhook("issue_comment", "created")
async def handle_new_comment(payload: dict) -> None:
    """Auto-handle new PR comments on watched repos."""
    from jamie.config import get_config
    from jamie.handlers.pr_comments import process_comment
    from jamie.models import PRComment
    from jamie.registry import AdapterRegistry

    repo = payload["repository"]["full_name"]

    # Extract PR number from either event type
    if "pull_request" in payload:
        pr_number = payload["pull_request"]["number"]
    elif "issue" in payload and payload["issue"].get("pull_request"):
        pr_number = payload["issue"]["number"]
    else:
        return  # Not a PR comment

    comment_data = payload["comment"]
    comment = PRComment(
        id=comment_data["id"],
        pr_id=pr_number,
        author=comment_data["user"]["login"],
        body=comment_data.get("body", ""),
        path=comment_data.get("path"),
        line=comment_data.get("line") or comment_data.get("original_line"),
        diff_hunk=comment_data.get("diff_hunk"),
        created_at=comment_data.get("created_at"),
        in_reply_to_id=comment_data.get("in_reply_to_id"),
    )

    config = get_config()
    adapters = AdapterRegistry.instantiate_from_config("source_control", config.source_control)

    for adapter in adapters:
        if repo in getattr(adapter, "watched_repos", []):
            pr = await adapter.get_pr(repo, pr_number)
            logger.info("Processing comment #%s on PR #%s in %s", comment.id, pr_number, repo)
            await process_comment(
                adapter, repo, pr_number, comment,
                pr_title=pr.title, pr_body=pr.body,
            )
            break
