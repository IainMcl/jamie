---
name: jamie-deploy
description: Monitor a deployment for errors after release
user_invocable: true
---

# /jamie-deploy

Watch a deployment for errors over a configurable period.

## Instructions

When the user invokes `/jamie-deploy`:

```bash
cd ~/src/jamie && python -m jamie deploy-watch <repo> [--duration 30] [--interval 2]
```

## What it does

- Monitors configured monitoring tools for new errors after a deployment
- Checks at regular intervals (default: every 2 minutes for 30 minutes)
- Sends alerts if errors are detected
- Reports final status: healthy or errors found
