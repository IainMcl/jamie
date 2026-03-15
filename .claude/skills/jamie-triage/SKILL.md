---
name: jamie-triage
description: Triage production errors from monitoring tools
user_invocable: true
---

# /jamie-triage

Triage recent production errors — analyze, correlate with deployments, and recommend actions.

## Instructions

When the user invokes `/jamie-triage`:

```bash
cd ~/src/jamie && python -m jamie triage
```

## What it does

- Queries all configured monitoring adapters (Sentry, Datadog) for recent errors
- Groups related errors together
- Correlates with recent PRs/deploys when possible
- Assesses severity and recommends actions (investigate, rollback, hotfix, monitor, ignore)
- Sends triage report via configured notification channels
