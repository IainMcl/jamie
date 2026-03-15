"""Core Pydantic models shared across adapters and handlers."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class Severity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class PRState(str, Enum):
    OPEN = "open"
    CLOSED = "closed"
    MERGED = "merged"


class CommentAction(str, Enum):
    """What jamie should do with a PR comment."""
    AUTO_FIX = "auto_fix"
    PROPOSE_FIX = "propose_fix"
    FLAG_HUMAN = "flag_human"
    AUTO_REPLY = "auto_reply"
    SKIP = "skip"


class TicketStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    IN_REVIEW = "in_review"
    DONE = "done"


class AlertStatus(str, Enum):
    ACTIVE = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


# --- Source Control ---


class PullRequest(BaseModel):
    id: int | str
    title: str
    body: str = ""
    state: PRState = PRState.OPEN
    author: str = ""
    branch: str = ""
    base_branch: str = ""
    url: str = ""
    repo: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ReviewComment(BaseModel):
    path: str
    line: int | None = None
    body: str
    severity: Severity = Severity.WARNING


class Review(BaseModel):
    pr_id: int | str
    summary: str = ""
    approved: bool = False
    comments: list[ReviewComment] = Field(default_factory=list)


class PRComment(BaseModel):
    id: int | str
    pr_id: int | str
    author: str = ""
    body: str = ""
    path: str | None = None
    line: int | None = None
    diff_hunk: str | None = None
    created_at: datetime | None = None
    in_reply_to_id: int | str | None = None
    is_resolved: bool = False


class Deployment(BaseModel):
    id: int | str
    repo: str = ""
    environment: str = ""
    ref: str = ""
    sha: str = ""
    status: str = ""
    created_at: datetime | None = None
    url: str = ""


# --- Monitoring ---


class MonitoringError(BaseModel):
    id: str
    title: str
    message: str = ""
    severity: Severity = Severity.ERROR
    count: int = 1
    first_seen: datetime | None = None
    last_seen: datetime | None = None
    source: str = ""  # which adapter reported it
    url: str = ""
    metadata: dict = Field(default_factory=dict)


class Metric(BaseModel):
    name: str
    value: float
    unit: str = ""
    tags: dict[str, str] = Field(default_factory=dict)
    timestamp: datetime | None = None


class Alert(BaseModel):
    id: str
    title: str
    status: AlertStatus = AlertStatus.ACTIVE
    severity: Severity = Severity.WARNING
    source: str = ""
    url: str = ""
    triggered_at: datetime | None = None
    metadata: dict = Field(default_factory=dict)


# --- Work Tracking ---


class Ticket(BaseModel):
    id: str
    title: str
    description: str = ""
    status: TicketStatus = TicketStatus.TODO
    priority: str = ""
    assignee: str = ""
    url: str = ""
    labels: list[str] = Field(default_factory=list)
    linked_prs: list[str] = Field(default_factory=list)
    source: str = ""  # which adapter reported it
    metadata: dict = Field(default_factory=dict)


# --- Notifications ---


class Notification(BaseModel):
    message: str
    severity: Severity = Severity.INFO
    channel: str | None = None  # specific channel override
    title: str | None = None
    url: str | None = None
    metadata: dict = Field(default_factory=dict)
