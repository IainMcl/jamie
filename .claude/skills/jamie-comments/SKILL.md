---
name: jamie-comments
description: Process and auto-handle PR review comments
user_invocable: true
---

# /jamie-comments

Process review comments on a pull request — auto-fix simple changes, reply to questions, flag complex ones.

## Instructions

When the user invokes `/jamie-comments`, do the following:

1. Ask for the PR if not provided.

2. Run:
   ```bash
   cd ~/src/jamie && python -m jamie comments <pr_ref>
   ```

3. To process without pushing fixes:
   ```bash
   python -m jamie comments <pr_ref> --no-push
   ```

## What it does

For each unresolved comment on the PR, jamie:

1. **Classifies** it: actionable code change, question, nitpick, praise, clarification
2. **Decides** what to do:
   - **Auto-fix**: Simple changes (typos, naming, error handling) — makes the change, pushes, replies
   - **Propose fix**: Medium complexity — shows the fix, waits for approval
   - **Flag for human**: Complex/risky — notifies with summary and suggested approach
   - **Auto-reply**: Answers questions from code context
   - **Skip**: Praise, acknowledgements, resolved threads
3. **Reports** a summary of all actions taken
