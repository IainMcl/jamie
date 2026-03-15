# Writing a new adapter

Jamie's adapter system is designed so that adding a new integration requires **one file and zero changes to core code**.

## Steps

### 1. Pick the category

Each adapter belongs to one of four categories:

| Category | Base class | Interface |
|----------|-----------|-----------|
| `source_control` | `SourceControlAdapter` | PRs, diffs, reviews, comments, deployments |
| `monitoring` | `MonitoringAdapter` | Errors, metrics, alerts |
| `work_tracking` | `WorkTrackingAdapter` | Tickets, status updates |
| `notification` | `NotificationAdapter` | Send messages |

### 2. Create the adapter file

Create `jamie/adapters/<category>/<name>.py`. For example, to add Grafana monitoring:

```python
# jamie/adapters/monitoring/grafana.py

from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx

from jamie.adapters.monitoring.base import MonitoringAdapter
from jamie.models import Alert, AlertStatus, Metric, MonitoringError, Severity
from jamie.registry import AdapterRegistry


@AdapterRegistry.register("monitoring", "grafana")
class GrafanaAdapter(MonitoringAdapter):
    """Grafana monitoring adapter."""

    def __init__(self, config: dict[str, Any]) -> None:
        super().__init__(config)
        self.base_url = config["base_url"]
        self.api_key = config["api_key"]

    async def get_errors(
        self, since: datetime, severity: Severity | None = None
    ) -> list[MonitoringError]:
        # Your implementation here
        ...

    async def get_error_detail(self, error_id: str) -> MonitoringError:
        ...

    async def get_metrics(
        self, query: str, timeframe_minutes: int = 60
    ) -> list[Metric]:
        ...

    async def get_alerts(
        self, status: AlertStatus | None = None
    ) -> list[Alert]:
        ...
```

Key points:
- **Decorate** with `@AdapterRegistry.register("category", "name")`
- **Inherit** from the category's base class
- **Accept** a `config: dict` in `__init__` — this comes from the user's YAML config
- **Implement** all abstract methods from the base class
- **Use `httpx`** for async HTTP calls (it's already a dependency)

### 3. Add config

Users add a section to their `~/.jamie/config.yaml`:

```yaml
monitoring:
  - adapter: grafana
    base_url: https://grafana.internal
    api_key: ${JAMIE_GRAFANA_API_KEY}
```

### 4. That's it

Jamie auto-discovers adapters by walking `jamie/adapters/` subpackages at startup. No imports or registration code needed anywhere else.

When a handler calls `AdapterRegistry.instantiate_from_config("monitoring", config.monitoring)`, your adapter is instantiated alongside any others the user has configured.

## Interface reference

### SourceControlAdapter

```python
async def get_pr(self, repo: str, pr_id: int | str) -> PullRequest
async def get_pr_diff(self, repo: str, pr_id: int | str) -> str
async def post_review(self, repo: str, pr_id: int | str, review: Review) -> None
async def list_prs(self, repo: str, state: str = "open", author: str | None = None) -> list[PullRequest]
async def get_deployments(self, repo: str, environment: str | None = None) -> list[Deployment]
async def get_pr_comments(self, repo: str, pr_id: int | str, since: datetime | None = None) -> list[PRComment]
async def reply_to_comment(self, repo: str, pr_id: int | str, comment_id: int | str, body: str) -> None
async def get_pr_branch(self, repo: str, pr_id: int | str) -> str
async def push_commit(self, repo: str, branch: str, changes: dict[str, str], message: str) -> str
```

### MonitoringAdapter

```python
async def get_errors(self, since: datetime, severity: Severity | None = None) -> list[MonitoringError]
async def get_error_detail(self, error_id: str) -> MonitoringError
async def get_metrics(self, query: str, timeframe_minutes: int = 60) -> list[Metric]
async def get_alerts(self, status: AlertStatus | None = None) -> list[Alert]
```

### WorkTrackingAdapter

```python
async def get_assigned_work(self, user: str | None = None) -> list[Ticket]
async def get_ticket(self, ticket_id: str) -> Ticket
async def get_ticket_context(self, ticket_id: str) -> dict[str, Any]
async def update_ticket(self, ticket_id: str, status: TicketStatus | None = None, **fields: Any) -> None
```

### NotificationAdapter

```python
async def send(self, notification: Notification) -> None
```

## Testing your adapter

Create `tests/test_<name>_adapter.py`:

```python
from jamie.adapters.monitoring.grafana import GrafanaAdapter
from jamie.registry import AdapterRegistry


def test_registration():
    AdapterRegistry.discover_adapters()
    cls = AdapterRegistry.get_class("monitoring", "grafana")
    assert cls is GrafanaAdapter


def test_init():
    adapter = GrafanaAdapter({"base_url": "https://grafana.local", "api_key": "test"})
    assert adapter.base_url == "https://grafana.local"
```

For integration tests with real APIs, use `pytest.mark.skipif` with an env var check so they don't run in CI without credentials.
