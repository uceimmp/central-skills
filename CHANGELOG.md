# Changelog

## 0.9.0

- Added privacy-safe Git commit attribution for skill sessions.
- Added `telemetry git-hook-install`, `git-hook-uninstall`, and `git-commit` commands.
- Emits `git_commit_detected` with time-to-first-commit and medium attribution confidence.

## 0.8.0

- Added before/after session-cost snapshots and cost delta calculation.
- Added context-token and context-limit snapshots.
- Added optional input, output, and total token counts.
- Added standalone `telemetry session-cost` snapshots.
- Added cost/context fields to skill and session completion events.

## 0.7.0

- Chat skill duration is measured automatically from skill start to first completion.
- Duplicate completions for one correlation ID are suppressed.
- Session completion now reports real session duration and only known aggregate values.
- VS Code skill templates report completion once and omit hard-coded duration zero.

## 0.6.0

- Added `central-skills telemetry export`.
- Added `--export` to `telemetry session-end`.
- Exports default to `.central-skills/telemetry/events.jsonl`.

## 0.5.0

- Added VS Code chat skill start/completion telemetry commands.
- Added explicit and inactivity-aware local session lifecycle tracking.
- Added `telemetry session-start` and `telemetry session-end`.
- Added package-version and session fields to local events.
- Updated installed skill templates with privacy-safe lifecycle instructions.

## 0.4.0

- Added a local JSONL telemetry POC with skill lifecycle events.
- Added `telemetry status`, `enable`, `disable`, `show`, `clear`, and `rate` commands.
- Added anonymous installation, session, and correlation IDs.
- Added privacy-safe allowlisting for prompts, code, paths, and secrets.

## 0.3.0

- Added a skill catalog with top-item ranking and interactive selection.
- Added `list-vscode-skills` for text and JSON catalog output.
- Added `--skill` for explicit single or repeated skill installation.
- Added `--all` to install prominent and hidden skills.
- Added the explicitly invocable hidden `test` skill.

## 0.2.0

- Added `install-vscode-skills` for workspace and user-profile skill installation.
- Added `uninstall-vscode-skills` with preservation of modified skill files.
- Added `--dry-run` and `--force` installer options.
- Embedded Therapist and Customer Support `SKILL.md` templates.

## 0.1.0

- Added `therapist` supportive wellness subcommand.
- Added explicit local crisis-response handling.
- Added `support` customer-support subcommand.
- Added support context from text files.
- Added TOML and environment-variable configuration.
- Added OpenAI-compatible chat completions API support using the Python standard library.
