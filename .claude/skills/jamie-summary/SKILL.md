---
name: jamie-summary
description: Summarize merged pull requests for the team
user_invocable: true
---

# /jamie-summary

Generate a concise summary of a merged pull request.

## Instructions

When the user invokes `/jamie-summary`:

1. Ask for the PR if not provided.

2. Run:
   ```bash
   cd ~/src/jamie && python -m jamie summary <pr_ref>
   ```

## What it does

- Fetches the PR diff, description, and commits
- Generates a 3-6 bullet point summary covering: what changed, why, impact, notable details
- Sends the summary via configured notification channels (terminal, Slack, GitHub comment)
