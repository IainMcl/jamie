---
name: jamie-review
description: AI-powered code review for pull requests
user_invocable: true
---

# /jamie-review

Review a pull request with AI — finds bugs, security issues, performance problems, and logic errors.

## Instructions

When the user invokes `/jamie-review`, do the following:

1. Ask the user for the PR to review if not provided (accepts URL or owner/repo#number format).

2. Run the review:
   ```bash
   cd ~/src/jamie && python -m jamie review <pr_ref>
   ```

   Examples:
   ```bash
   python -m jamie review https://github.com/org/repo/pull/42
   python -m jamie review org/repo#42
   ```

3. To review without posting comments back to GitHub:
   ```bash
   python -m jamie review <pr_ref> --no-post
   ```

## What it does

- Fetches the PR diff and description from GitHub
- Sends to Claude with a paranoid reviewer system prompt
- Identifies bugs, security issues, performance problems, and logic errors
- Posts review comments directly on the PR (unless --no-post)
- Returns a summary with approval status and all comments

## Focus areas

- Bugs: null access, off-by-one, race conditions, missing error handling
- Security: injection, exposed secrets, auth bypasses
- Performance: N+1 queries, unbounded loops, blocking async
- Correctness: edge cases, incorrect assumptions, missing validation
