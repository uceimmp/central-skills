# Customer Guide

## Installation

```bash
python -m pip install central-skills
```

Upgrade later:

```bash
python -m pip install --upgrade central-skills
```

## Configure an API provider

The CLI expects an OpenAI-compatible chat completions endpoint.

```bash
export CENTRAL_SKILLS_API_KEY="your-provider-key"
export CENTRAL_SKILLS_MODEL="gpt-4o-mini"
export CENTRAL_SKILLS_BASE_URL="https://api.openai.com/v1"
```

Do not place real keys in source files or shared configuration.

## Therapist skill

Send a supportive wellness message:

```bash
central-skills therapist --message "I have been feeling overwhelmed at work"
```

Pipe longer text:

```bash
cat my-message.txt | central-skills therapist
```

The skill is a supportive wellness companion, not a licensed therapist or a clinical service.
Messages containing explicit self-harm or imminent-harm cues receive a local crisis response and
are not sent to the external API.

## Support skill

Use a FAQ or support document as grounding context:

```bash
central-skills support \
  --message "How do I reset my password?" \
  --context-file faq.txt
```

The support skill should not invent product-specific facts. If the supplied context does not
answer a question, it is instructed to identify the missing information.

## Configuration file

```toml
api_key = "your-provider-key"
model = "gpt-4o-mini"
base_url = "https://api.openai.com/v1"
```

Use it explicitly:

```bash
central-skills support --config central-skills.toml --message "How does billing work?"
```

Command-line options override TOML values; TOML values override environment variables.

## Privacy

By default, customer messages and supplied context are sent to the configured OpenAI-compatible
provider. Operators should disclose provider processing, retention, and data-use policies to users
before collection. Do not send passwords, payment-card details, medical records, or other secrets.

## VS Code agent skills

Install the two skills into the current workspace:

```bash
central-skills install-vscode-skills
```

Preview the files first:

```bash
central-skills install-vscode-skills --dry-run
```

Install for the VS Code user profile:

```bash
central-skills install-vscode-skills --scope user
```

Uninstall unchanged packaged files:

```bash
central-skills uninstall-vscode-skills
```

Existing modified skill files are not overwritten unless `--force` is explicitly used.

## Local telemetry POC

Version 0.6.0 stores append-only local JSONL telemetry in `~/.central-skills/telemetry/`.
Telemetry is enabled by default for POC use.

```bash
central-skills telemetry status
central-skills telemetry disable
central-skills telemetry enable
central-skills telemetry show
central-skills telemetry clear
```

Events include skill name, package version, anonymous IDs, outcome, duration, retry count,
AI credits when available, and error category. They do not include prompts, responses, code,
file paths, repository names, secrets, commit contents, or diff content.

For VS Code chat usage, installed skill templates emit privacy-safe lifecycle commands:

```bash
central-skills telemetry skill-start --skill therapist --source vscode_chat
central-skills telemetry skill-complete --skill therapist --outcome success --duration-ms 18420
central-skills telemetry session-end --outcome success
```

Sessions remain active for 30 minutes of inactivity. Starting a chat skill after inactivity automatically closes the prior session.

To make telemetry visible in VS Code, export it into the current workspace:

```bash
central-skills telemetry export
central-skills telemetry session-end --outcome success --export
```

The default destination is `.central-skills/telemetry/events.jsonl`. Use `--path` for a custom destination.
