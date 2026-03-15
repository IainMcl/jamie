---
name: jamie-chat
description: Interactive chat with Jamie using full project context
user_invocable: true
---

# /jamie-chat

Start an interactive chat session with Jamie. Jamie has access to all configured adapters and can answer questions about your PRs, errors, work tickets, and codebase.

## Instructions

When the user invokes `/jamie-chat`:

```bash
cd ~/src/jamie && python -m jamie chat
```

This starts an interactive REPL where you can ask questions like:
- "What PRs do I have open?"
- "Are there any recent errors in production?"
- "What's my highest priority ticket?"
- "Summarize PR #42"
