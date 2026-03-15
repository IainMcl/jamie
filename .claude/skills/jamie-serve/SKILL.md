---
name: jamie-serve
description: Start or stop the Jamie webhook server and scheduler
user_invocable: true
---

# /jamie-serve

Start or manage the Jamie webhook server and background scheduler.

## Instructions

When the user invokes `/jamie-serve`, do the following:

1. Start the Jamie server by running:
   ```bash
   cd ~/src/jamie && python -m jamie serve
   ```
   Or with custom options:
   ```bash
   python -m jamie serve --host 0.0.0.0 --port 8787 --reload
   ```

2. To check the server status:
   ```bash
   curl http://localhost:8787/health
   ```

3. To check Jamie's configuration and adapter status:
   ```bash
   python -m jamie status
   ```

## Options

- `--host`: Bind address (default: 127.0.0.1)
- `--port`: Port number (default: 8787)
- `--reload`: Enable auto-reload for development

## What it does

- Starts a FastAPI server that receives webhooks from GitHub (and other source control providers)
- Runs the APScheduler for periodic tasks (monitoring polls, health reports, work checks)
- Discovers and loads all configured adapters from `~/.jamie/config.yaml`
