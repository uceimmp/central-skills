from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from pathlib import Path

from .api import APIError, chat_completion
from .config import load_config, setting
from .prompts import CRISIS_RESPONSE, SUPPORT_SYSTEM_PROMPT, THERAPIST_SYSTEM_PROMPT, needs_crisis_response
from .telemetry import (
    classify_error,
    clear_events,
    disable_telemetry,
    enable_telemetry,
    emit_session_completed,
    emit_session_rated,
    emit_skill_completed,
    emit_skill_invoked,
    emit_chat_skill_invoked,
    emit_chat_skill_completed,
    start_session,
    end_session,
    events_path,
    telemetry_status_text,
    latest_session_id,
    read_events,
    export_events,
    record_session_snapshot,
    install_git_hook,
    uninstall_git_hook,
    record_git_commit,
)
from .vscode_skills import catalog_entries, format_catalog, install_skills, uninstall_skills


def _read_message(args: argparse.Namespace) -> str:
    if args.message and args.message_file:
        raise ValueError("Use --message or --message-file, not both")
    if args.message:
        return args.message.strip()
    if args.message_file:
        return Path(args.message_file).expanduser().read_text(encoding="utf-8").strip()
    if not sys.stdin.isatty():
        return sys.stdin.read().strip()
    raise ValueError("Provide --message, --message-file, or pipe a message through stdin")


def _read_context(path: str | None) -> str:
    if not path:
        return ""
    return Path(path).expanduser().read_text(encoding="utf-8").strip()


def _base_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="central-skills")
    subcommands = parser.add_subparsers(dest="skill", required=True)

    for name in ("therapist", "support"):
        skill = subcommands.add_parser(name, help=f"Run the {name} skill")
        skill.add_argument("--message", help="Message to send")
        skill.add_argument("--message-file", help="Read the message from a text file")
        skill.add_argument("--config", help="TOML configuration file")
        skill.add_argument("--model", help="Model name")
        skill.add_argument("--base-url", help="OpenAI-compatible API base URL")
        skill.add_argument("--context-file", help="Support context or FAQ text file")

    # Add subcommands for installing and uninstalling VS Code agent skills
    install = subcommands.add_parser("install-vscode-skills", help="Install Central Skills into VS Code")
    install.add_argument("--scope", choices=("workspace", "user"), default="workspace")
    install.add_argument("--dry-run", action="store_true", help="Preview without writing files")
    install.add_argument("--force", action="store_true", help="Overwrite existing skill files")
    install.add_argument("--skill", action="append", dest="skills", metavar="NAME",
                         help="Install a selected catalog skill; repeat for multiple skills")
    install.add_argument("--all", action="store_true", dest="all_skills",
                         help="Install every skill in the catalog, including hidden skills")

    uninstall = subcommands.add_parser("uninstall-vscode-skills", help="Remove packaged Central Skills from VS Code")
    uninstall.add_argument("--scope", choices=("workspace", "user"), default="workspace")
    uninstall.add_argument("--dry-run", action="store_true", help="Preview without removing files")

    catalog = subcommands.add_parser("list-vscode-skills", help="List available VS Code skills")
    catalog.add_argument("--json", action="store_true", help="Print the catalog as JSON")
    catalog.add_argument("--scope", choices=("workspace", "user"), default="workspace")
    catalog.add_argument("--no-prompt", action="store_true", help="Do not ask for a catalog selection")

    telemetry = subcommands.add_parser("telemetry", help="Manage local telemetry")
    telemetry_commands = telemetry.add_subparsers(dest="telemetry_action", required=True)
    telemetry_commands.add_parser("status", help="Show local telemetry status")
    telemetry_commands.add_parser("enable", help="Enable local telemetry")
    telemetry_commands.add_parser("disable", help="Disable local telemetry")
    telemetry_commands.add_parser("show", help="Show collected local events")

    rate = telemetry_commands.add_parser("rate", help="Rate the most recent local session")
    rate.add_argument("--helpful", choices=("yes", "no"), required=True)
    rate.add_argument("--reason", choices=(
        "more_accurate", "faster", "lower_cost", "better_guidance",
        "could_not_complete", "wrong", "too_slow", "unclear",
    ))

    telemetry_commands.add_parser("clear", help="Delete collected local telemetry events")

    export = telemetry_commands.add_parser("export", help="Export local JSONL events into the workspace")
    export.add_argument("--path", help="Custom destination file or directory")

    chat_start = telemetry_commands.add_parser("skill-start", help="Record an in-chat skill invocation")
    chat_start.add_argument("--skill", dest="chat_skill_name", required=True)
    chat_start.add_argument("--source", default="vscode_chat")
    chat_start.add_argument("--session-cost", type=float)
    chat_start.add_argument("--context-tokens", type=int)
    chat_start.add_argument("--context-limit", type=int)

    chat_complete = telemetry_commands.add_parser("skill-complete", help="Record an in-chat skill completion")
    chat_complete.add_argument("--skill", dest="chat_skill_name", required=True)
    chat_complete.add_argument("--outcome", choices=("success", "failure", "cancelled"), required=True)
    chat_complete.add_argument("--duration-ms", type=int, default=0)
    chat_complete.add_argument("--retry-count", type=int, default=0)
    chat_complete.add_argument("--ai-credits", type=float)
    chat_complete.add_argument("--input-tokens", type=int)
    chat_complete.add_argument("--output-tokens", type=int)
    chat_complete.add_argument("--total-tokens", type=int)
    chat_complete.add_argument("--error-category")
    chat_complete.add_argument("--correlation-id")
    chat_complete.add_argument("--session-cost", type=float)
    chat_complete.add_argument("--context-tokens", type=int)
    chat_complete.add_argument("--context-limit", type=int)

    telemetry_commands.add_parser("session-start", help="Start or continue a local chat session")

    session_end = telemetry_commands.add_parser("session-end", help="End the local chat session")
    session_end.add_argument("--outcome", choices=("success", "failure", "cancelled"), default="success")
    session_end.add_argument("--export", action="store_true", help="Export events into the current workspace")
    session_end.add_argument("--session-cost", type=float)
    session_end.add_argument("--context-tokens", type=int)
    session_end.add_argument("--context-limit", type=int)

    session_cost = telemetry_commands.add_parser("session-cost", help="Record a VS Code session cost/context snapshot")
    session_cost.add_argument("--cost", type=float, required=True)
    session_cost.add_argument("--phase", choices=("before", "after"), default="after")
    session_cost.add_argument("--context-tokens", type=int)
    session_cost.add_argument("--context-limit", type=int)

    git_hook_install = telemetry_commands.add_parser("git-hook-install", help="Install a post-commit hook")
    git_hook_install.add_argument("--workspace", help="Git workspace path")

    git_hook_uninstall = telemetry_commands.add_parser("git-hook-uninstall", help="Remove the Central post-commit hook")
    git_hook_uninstall.add_argument("--workspace", help="Git workspace path")

    git_commit = telemetry_commands.add_parser("git-commit", help="Record a Git commit attribution event")
    git_commit.add_argument("--workspace", help="Git workspace path")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _base_parser()
    args = parser.parse_args(argv)

    skill_session = args.skill in ("therapist", "support")
    session_id = str(uuid.uuid4()) if skill_session else ""
    correlation_id = str(uuid.uuid4()) if skill_session else ""
    started_at = time.perf_counter() if skill_session else 0.0

    try:
        if args.skill == "telemetry":
            action = args.telemetry_action
            if action == "status":
                print(telemetry_status_text())
            elif action == "enable":
                enable_telemetry()
                print("Telemetry enabled")
            elif action == "disable":
                disable_telemetry()
                print("Telemetry disabled")
            elif action == "clear":
                print(f"Cleared {clear_events()} local telemetry events")
            elif action == "show":
                for event in read_events():
                    print(json.dumps(event, sort_keys=True))
            elif action == "export":
                target, count = export_events(args.path)
                print(f"Exported {count} telemetry events to {target}")
            elif action == "rate":
                active_session_id = latest_session_id()
                if not active_session_id:
                    raise ValueError("No local session is available to rate")
                helpful = args.helpful == "yes"
                emit_session_rated(active_session_id, helpful, args.reason)
                print("Session rating recorded locally")
            elif action == "skill-start":
                event = emit_chat_skill_invoked(
                    args.chat_skill_name,
                    args.source,
                    session_cost=args.session_cost,
                    context_tokens=args.context_tokens,
                    context_limit=args.context_limit,
                )
                if event:
                    print(f"Skill session: {event['session_id']}")
                    print(f"Correlation ID: {event['correlation_id']}")
                else:
                    print("Telemetry is disabled")
            elif action == "skill-complete":
                event = emit_chat_skill_completed(
                    args.chat_skill_name,
                    outcome=args.outcome,
                    duration_ms=args.duration_ms,
                    retry_count=args.retry_count,
                    ai_credits=args.ai_credits,
                    input_tokens=args.input_tokens,
                    output_tokens=args.output_tokens,
                    total_tokens=args.total_tokens,
                    error_category=args.error_category,
                    correlation_id=args.correlation_id,
                    session_cost_after=args.session_cost,
                    context_tokens=args.context_tokens,
                    context_limit=args.context_limit,
                )
                if event:
                    print(f"Skill completed: {event['correlation_id']}")
                else:
                    print("Telemetry is disabled")
            elif action == "session-start":
                active_session_id = start_session()
                print(f"Session started: {active_session_id}")
            elif action == "session-end":
                if args.session_cost is not None:
                    record_session_snapshot(
                        session_cost=args.session_cost,
                        context_tokens=args.context_tokens,
                        context_limit=args.context_limit,
                        phase="after",
                    )
                event = end_session(outcome=args.outcome)
                if event:
                    print(f"Session ended: {event['session_id']}")
                    if args.export:
                        target, count = export_events()
                        print(f"Exported {count} telemetry events to {target}")
                else:
                    print("No active local session")
            elif action == "session-cost":
                snapshot = record_session_snapshot(
                    session_cost=args.cost,
                    context_tokens=args.context_tokens,
                    context_limit=args.context_limit,
                    phase=args.phase,
                )
                print(json.dumps(snapshot, sort_keys=True))
            elif action == "git-hook-install":
                hook = install_git_hook(args.workspace)
                print(f"Git hook installed: {hook}")
            elif action == "git-hook-uninstall":
                removed = uninstall_git_hook(args.workspace)
                print("Git hook removed" if removed else "No Central Git hook found")
            elif action == "git-commit":
                event = record_git_commit(args.workspace)
                if event:
                    print("Git commit attribution recorded")
                else:
                    print("No attributable skill session found")
            return 0

        if skill_session:
            emit_skill_invoked(args.skill, session_id, correlation_id, "cli")

        if args.skill == "list-vscode-skills":
            entries = catalog_entries()
            if args.json:
                print(json.dumps(entries, indent=2))
                return 0

            print(format_catalog(entries))
            if not args.no_prompt and sys.stdin.isatty():
                selection = input("\nSelect a number or skill name (Enter to close): ").strip()
                if selection:
                    selected_name = None
                    if selection.isdigit():
                        index = int(selection)
                        if 1 <= index <= len(entries):
                            selected_name = entries[index - 1]["name"]
                    elif selection in {entry["name"] for entry in entries}:
                        selected_name = selection

                    if not selected_name:
                        raise ValueError("Invalid skill selection")

                    changes = install_skills(args.scope, skill_names=(selected_name,))
                    for path, status in changes:
                        print(f"{status}: {path}")
            return 0

        if args.skill == "install-vscode-skills":
            if args.all_skills and args.skills:
                raise ValueError("Use --all or --skill, not both")
            changes = install_skills(
                args.scope,
                dry_run=args.dry_run,
                force=args.force,
                skill_names=tuple(args.skills) if args.skills else None,
                all_skills=args.all_skills,
            )
            for path, status in changes:
                print(f"{status}: {path}")
            return 0

        if args.skill == "uninstall-vscode-skills":
            changes = uninstall_skills(args.scope, dry_run=args.dry_run)
            for path, status in changes:
                print(f"{status}: {path}")
            return 0

        config = load_config(args.config)
        api_key = setting(config, None, "api_key", "CENTRAL_SKILLS_API_KEY", "")
        model = setting(config, args.model, "model", "CENTRAL_SKILLS_MODEL", "gpt-4o-mini")
        base_url = setting(config, args.base_url, "base_url", "CENTRAL_SKILLS_BASE_URL", "https://api.openai.com/v1")
        message = _read_message(args)
        if not message:
            raise ValueError("The message cannot be empty")

        if args.skill == "therapist":
            if needs_crisis_response(message):
                print(CRISIS_RESPONSE)
                duration_ms = int((time.perf_counter() - started_at) * 1000)
                emit_skill_completed(args.skill, session_id, correlation_id, "success", duration_ms)
                emit_session_completed(session_id, (args.skill,), "success", duration_ms)
                return 0

            system_prompt = THERAPIST_SYSTEM_PROMPT
            messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": message}]
        else:
            context = _read_context(args.context_file)
            system_prompt = SUPPORT_SYSTEM_PROMPT
            if context:
                system_prompt += f"\n\nSUPPLIED CONTEXT:\n{context}"
            messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": message}]

        if not api_key:
            raise APIError("Missing API key. Set CENTRAL_SKILLS_API_KEY or configure api_key in TOML.")

        print(chat_completion(base_url, api_key, model, messages))
        duration_ms = int((time.perf_counter() - started_at) * 1000)
        emit_skill_completed(args.skill, session_id, correlation_id, "success", duration_ms)
        emit_session_completed(session_id, (args.skill,), "success", duration_ms)
        return 0

    except (APIError, FileNotFoundError, OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        if skill_session:
            duration_ms = int((time.perf_counter() - started_at) * 1000)
            error_category = classify_error(exc)
            emit_skill_completed(
                args.skill,
                session_id,
                correlation_id,
                "failure",
                duration_ms,
                error_category=error_category,
            )
            emit_session_completed(
                session_id,
                (args.skill,),
                "failure",
                duration_ms,
                error_category=error_category,
            )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
