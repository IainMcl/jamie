---
name: jamie-health
description: Generate a daily health report from monitoring tools
user_invocable: true
---

# /jamie-health

Generate a narrative health report from all configured monitoring tools.

## Instructions

When the user invokes `/jamie-health`:

```bash
cd ~/src/jamie && python -m jamie health
```

## What it does

- Pulls metrics (error rates, latency, availability) from all monitoring adapters
- Lists active and recently resolved alerts
- Generates a narrative assessment: healthy/degraded/unhealthy with justification
- Identifies trends and action items
- Sends report via configured notification channels
