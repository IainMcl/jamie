---
name: jamie-work
description: Discover assigned work and plan your day
user_invocable: true
---

# /jamie-work

Find work assigned to you and get a prioritized plan for the day.

## Instructions

When the user invokes `/jamie-work`:

```bash
cd ~/src/jamie && python -m jamie work
```

## What it does

- Queries all configured work trackers (Jira, Linear, GitHub Issues) for assigned tickets
- Presents a prioritized list with context
- For each ticket: summarizes what needs to be done, suggests first steps, estimates complexity
- Recommends which ticket to start with
- Checks for existing branches/PRs in progress
