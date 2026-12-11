# Central Skills

A Python CLI package containing two customer-callable skills:

- `therapist`: supportive wellness chat, not diagnosis or clinical treatment
- `support`: customer support answers grounded in optional supplied context

## Install

For local development:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

For PyPI installation:

```bash
python -m pip install central-skills
```

## Configure

Set an OpenAI-compatible API key:

```bash
export CENTRAL_SKILLS_API_KEY="your-key"
export CENTRAL_SKILLS_MODEL="gpt-4o-mini"
export CENTRAL_SKILLS_BASE_URL="https://api.openai.com/v1"
```

Optional TOML configuration:

```toml
api_key = "your-key"
model = "gpt-4o-mini"
base_url = "https://api.openai.com/v1"
```

Pass `--config central-skills.example.toml`, or set `CENTRAL_SKILLS_CONFIG`.
CLI values override TOML values, then environment variables.

## Usage

Supportive wellness chat:

```bash
central-skills therapist --message "I am feeling overwhelmed about work"
```

Pipe a message:

```bash
printf "I am stressed" | central-skills therapist
```

Customer support with product context:

```bash
central-skills support \
  --message "How do I reset the password?" \
  --context-file docs/faq.txt
```

Read a message from a file:

```bash
central-skills support --message-file customer-message.txt --context-file faq.txt
```

Explicit crisis cues trigger a local safety response and do not send the message to the configured API.

## Install skills into VS Code

Install the packaged Therapist and Customer Support skills into the current Git workspace:

```bash
central-skills install-vscode-skills
```

This creates:

```text
.github/skills/therapist/SKILL.md
.github/skills/support/SKILL.md
```

Preview changes without writing files:

```bash
central-skills install-vscode-skills --dry-run
```

Install for your VS Code user profile instead of one workspace:

```bash
central-skills install-vscode-skills --scope user
```

Overwrite existing Central Skills files explicitly:

```bash
central-skills install-vscode-skills --force
```

Remove only unchanged packaged skill files:

```bash
central-skills uninstall-vscode-skills
central-skills uninstall-vscode-skills --scope user
```

Modified skill files are preserved during uninstallation. Workspace skill installations affect only the detected Git workspace.

List the top skills and optionally select one interactively:

```bash
central-skills list-vscode-skills
```

For automation or a noninteractive terminal:

```bash
central-skills list-vscode-skills --no-prompt
central-skills list-vscode-skills --json
```

Install one specific skill:

```bash
central-skills install-vscode-skills --skill test
central-skills install-vscode-skills --skill therapist --skill support
```

Install every catalog skill, including hidden skills:

```bash
central-skills install-vscode-skills --all
```

Hidden skills are explicitly invocable in VS Code with a slash command such as `/test`, but are not automatically selected by model discovery.

## Safety note

The therapist skill is a supportive wellness companion. It does not diagnose conditions, prescribe
or alter treatment, replace professional care, or provide a regulated clinical service. For immediate
danger, users should contact local emergency services or an appropriate crisis service.

## Test

```bash
python -m unittest discover -s tests
```

## Publishing

Prepare and validate release artifacts:

```bash
python -m pip install --upgrade build twine
python -m unittest discover -s tests
python -m build
python -m twine check dist/*
```

The automated GitHub workflow publishes distributions when a GitHub Release is published.
See `docs/PUBLISHING.md` for trusted-publishing setup and release verification.

## Customer interaction

After publication, a customer installs the CLI and configures their own provider key:

```bash
python -m pip install central-skills
export CENTRAL_SKILLS_API_KEY="your-provider-key"
central-skills therapist --message "I feel overwhelmed today"
central-skills support --message "How do I reset my password?" --context-file faq.txt
```

A file or stdin can provide the message:

```bash
cat customer-message.txt | central-skills support --context-file faq.txt
```

See `docs/CUSTOMER_GUIDE.md` for privacy, configuration, crisis behavior, and support examples.

## Local telemetry POC

Telemetry is enabled by default for this POC and stores append-only JSONL events locally:

```text
~/.central-skills/telemetry/events.jsonl
~/.central-skills/telemetry/state.json
```

Control telemetry with:

```bash
central-skills telemetry status
central-skills telemetry disable
central-skills telemetry enable
central-skills telemetry show
central-skills telemetry clear
```

Rate the latest completed local session:

```bash
central-skills telemetry rate --helpful yes --reason more_accurate
central-skills telemetry rate --helpful no --reason too_slow
```

The POC records only skill lifecycle metadata: skill name, package version, IDs, outcome, duration,
retry count, AI credits when known, and error category. It does not collect prompts, responses, code,
file paths, repository names, secrets, or commit contents.

Record VS Code chat skill usage:

```bash
central-skills telemetry skill-start --skill therapist --source vscode_chat --session-cost 1.5 --context-tokens 39000 --context-limit 1000000
central-skills telemetry skill-complete --skill therapist --outcome success --session-cost 1.65 --input-tokens 420 --output-tokens 180 --total-tokens 600
central-skills telemetry session-end --outcome success --session-cost 1.65 --context-tokens 39000 --context-limit 1000000 --export
```

Record a snapshot separately:

```bash
central-skills telemetry session-cost --cost 1.5 --phase before --context-tokens 39000 --context-limit 1000000
central-skills telemetry session-cost --cost 1.65 --phase after
```

The event payload calculates `session_cost_delta = session_cost_after - session_cost_before`. Credit values are customer-observed snapshots; provider token counts are accepted only when supplied by the customer or provider.

Record Git commit attribution:

```bash
central-skills telemetry git-hook-install
central-skills telemetry git-commit --workspace /path/to/repository
central-skills telemetry git-hook-uninstall
```

The post-commit hook emits `git_commit_detected` within a 24-hour skill-session attribution window.
It records only a privacy-safe repository hash, session/skill IDs, timing, and medium confidence.
It does not store commit names, messages, hashes, file paths, diffs, or code.
