# Configuration reference

Jamie uses two files for configuration:

- **`~/.jamie/config.yaml`** — Structure and settings. Safe to commit (no secrets).
- **`~/.jamie/.env`** — Secret values (API keys, tokens). Never committed.

Secrets are referenced in the YAML using `${ENV_VAR}` syntax, which Jamie resolves at load time from the environment or `.env` file.

## Full config example

```yaml
ai:
  model: claude-sonnet-4-20250514
  api_key: ${JAMIE_ANTHROPIC_API_KEY}

source_control:
  - adapter: github
    token: ${JAMIE_GITHUB_TOKEN}
    webhook_secret: ${JAMIE_GITHUB_WEBHOOK_SECRET}
    watched_repos:
      - org/repo1
      - org/repo2

monitoring:
  - adapter: sentry
    auth_token: ${JAMIE_SENTRY_AUTH_TOKEN}
    org: my-org
    projects: [api, web]
  - adapter: datadog
    api_key: ${JAMIE_DATADOG_API_KEY}
    app_key: ${JAMIE_DATADOG_APP_KEY}
    services: [api-service, web-service]

work_tracking:
  - adapter: jira
    base_url: https://mycompany.atlassian.net
    email: me@company.com
    api_token: ${JAMIE_JIRA_API_TOKEN}
    project: PROJ
    assignee: me

notifications:
  channels:
    - adapter: terminal
    - adapter: macos
    - adapter: slack
      webhook_url: ${JAMIE_SLACK_WEBHOOK_URL}
      channel: "#dev-notifications"
    - adapter: github_comment
      token: ${JAMIE_GITHUB_TOKEN}

schedule:
  health_report_cron: "0 9 * * *"       # daily 9am
  work_check_cron: "0 9 * * 1-5"        # weekday mornings
  monitoring_poll_interval_min: 5
  deploy_watch_duration_min: 30
  deploy_watch_interval_min: 2
```

## Config sections

### `ai`

| Field | Default | Description |
|-------|---------|-------------|
| `model` | `claude-sonnet-4-20250514` | Claude model to use for AI tasks |
| `api_key` | — | Anthropic API key |

### `source_control`

A list of source control adapters. Each entry requires an `adapter` field.

#### GitHub adapter

| Field | Required | Description |
|-------|----------|-------------|
| `adapter` | yes | Must be `github` |
| `token` | yes | GitHub personal access token with `repo` scope |
| `webhook_secret` | no | Secret for verifying webhook signatures |
| `watched_repos` | no | List of `owner/repo` strings to auto-review |

### `monitoring`

A list of monitoring adapters.

#### Sentry adapter

| Field | Required | Description |
|-------|----------|-------------|
| `adapter` | yes | Must be `sentry` |
| `auth_token` | yes | Sentry API auth token |
| `org` | yes | Sentry organization slug |
| `projects` | no | List of Sentry project slugs to monitor |

#### Datadog adapter

| Field | Required | Description |
|-------|----------|-------------|
| `adapter` | yes | Must be `datadog` |
| `api_key` | yes | Datadog API key |
| `app_key` | yes | Datadog application key |
| `services` | no | List of service names to monitor |

### `work_tracking`

A list of work tracking adapters.

#### Jira adapter

| Field | Required | Description |
|-------|----------|-------------|
| `adapter` | yes | Must be `jira` |
| `base_url` | yes | Jira Cloud URL (e.g. `https://company.atlassian.net`) |
| `email` | yes | Your Jira account email |
| `api_token` | yes | Jira API token |
| `project` | no | Default project key to filter tickets |
| `assignee` | no | Default assignee to filter tickets |

### `notifications`

Contains a `channels` list of notification adapters.

#### Terminal adapter

No configuration required. Prints notifications to stdout.

```yaml
- adapter: terminal
```

#### macOS adapter

No configuration required. Uses macOS Notification Center via `osascript`.

```yaml
- adapter: macos
```

#### Slack adapter

| Field | Required | Description |
|-------|----------|-------------|
| `adapter` | yes | Must be `slack` |
| `webhook_url` | yes | Slack incoming webhook URL |
| `channel` | no | Override channel (e.g. `#dev-notifications`) |

#### GitHub comment adapter

Posts notifications as comments on PRs/issues. Requires `repo` and `issue_number` in the notification metadata.

| Field | Required | Description |
|-------|----------|-------------|
| `adapter` | yes | Must be `github_comment` |
| `token` | yes | GitHub token with `repo` scope |

### `schedule`

| Field | Default | Description |
|-------|---------|-------------|
| `health_report_cron` | `0 9 * * *` | Cron expression for daily health reports |
| `work_check_cron` | `0 9 * * 1-5` | Cron expression for weekday work discovery |
| `monitoring_poll_interval_min` | `5` | Minutes between monitoring polls |
| `deploy_watch_duration_min` | `30` | How long to watch a deployment |
| `deploy_watch_interval_min` | `2` | How often to check during deploy watch |

## Environment variables

All secrets use the `${VAR}` syntax in YAML. The corresponding `.env` file:

```bash
JAMIE_ANTHROPIC_API_KEY=sk-ant-...
JAMIE_GITHUB_TOKEN=ghp_...
JAMIE_GITHUB_WEBHOOK_SECRET=your-secret
JAMIE_SENTRY_AUTH_TOKEN=...
JAMIE_DATADOG_API_KEY=...
JAMIE_DATADOG_APP_KEY=...
JAMIE_JIRA_API_TOKEN=...
JAMIE_SLACK_WEBHOOK_URL=https://hooks.slack.com/...
```

## Config file locations

Jamie searches for config in order:

1. Path passed via `--config / -c` flag
2. `~/.jamie/config.yaml`
3. `./config.yaml` (current directory)

The `.env` file is loaded from the same directory as the config file.
