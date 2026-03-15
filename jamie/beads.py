"""Wrapper for the beads (bd) CLI for work tracking."""

from __future__ import annotations

import json
import logging
import subprocess
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class BeadIssue:
    id: str
    title: str
    status: str = "open"
    priority: str = ""
    assignee: str = ""
    description: str = ""
    parent: str | None = None


class BeadsClient:
    """Wraps the `bd` CLI for programmatic access to beads databases."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path

    def _run(self, args: list[str], json_output: bool = True) -> Any:
        """Execute a bd command and return parsed output."""
        cmd = ["bd"]
        if self.db_path:
            cmd.extend(["--db", self.db_path])
        if json_output:
            cmd.append("--json")
        cmd.extend(args)

        logger.debug("Running: %s", " ".join(cmd))
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
        )

        if result.returncode != 0:
            logger.error("bd command failed: %s\nstderr: %s", " ".join(cmd), result.stderr)
            raise RuntimeError(f"bd command failed: {result.stderr.strip()}")

        if json_output and result.stdout.strip():
            return json.loads(result.stdout)
        return result.stdout.strip()

    def create(
        self,
        title: str,
        *,
        priority: int = 2,
        issue_type: str = "task",
        description: str = "",
        assignee: str = "",
        parent: str | None = None,
        labels: list[str] | None = None,
    ) -> str:
        """Create a new beads issue. Returns the issue ID."""
        args = ["create", title, "-p", str(priority), "-t", issue_type]
        if description:
            args.extend(["-d", description])
        if assignee:
            args.extend(["-a", assignee])
        if parent:
            args.extend(["--parent", parent])
        if labels:
            args.extend(["-l", ",".join(labels)])
        args.append("--silent")

        result = self._run(args, json_output=False)
        return result.strip()

    def update(
        self,
        issue_id: str,
        *,
        status: str | None = None,
        comment: str | None = None,
        assignee: str | None = None,
        priority: int | None = None,
    ) -> None:
        """Update an existing beads issue."""
        args = ["update", issue_id]
        if status:
            args.extend(["--status", status])
        if comment:
            args.extend(["--comment", comment])
        if assignee:
            args.extend(["--assignee", assignee])
        if priority is not None:
            args.extend(["-p", str(priority)])
        self._run(args, json_output=False)

    def close(self, issue_id: str, comment: str | None = None) -> None:
        """Close an issue."""
        args = ["close", issue_id]
        if comment:
            args.extend(["--comment", comment])
        self._run(args, json_output=False)

    def show(self, issue_id: str) -> dict[str, Any]:
        """Get full details for an issue."""
        return self._run(["show", issue_id])

    def ready(self) -> list[dict[str, Any]]:
        """List issues with no open blockers."""
        result = self._run(["ready"])
        if isinstance(result, list):
            return result
        return []

    def list_issues(
        self,
        *,
        status: str | None = None,
        assignee: str | None = None,
        parent: str | None = None,
    ) -> list[dict[str, Any]]:
        """List issues with optional filters."""
        args = ["list"]
        if status:
            args.extend(["--status", status])
        if assignee:
            args.extend(["--assignee", assignee])
        if parent:
            args.extend(["--parent", parent])
        result = self._run(args)
        if isinstance(result, list):
            return result
        return []

    def add_dependency(self, child_id: str, parent_id: str) -> None:
        """Add a blocking dependency between issues."""
        self._run(["dep", "add", child_id, parent_id], json_output=False)
