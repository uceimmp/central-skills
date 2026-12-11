from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .api import APIError, chat_completion
from .config import load_config, setting
from .prompts import CRISIS_RESPONSE, SUPPORT_SYSTEM_PROMPT, THERAPIST_SYSTEM_PROMPT, needs_crisis_response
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
    
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _base_parser()
    args = parser.parse_args(argv)

    try:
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
            changes = install_skills(args.scope, dry_run=args.dry_run, force=args.force,
                                     skill_names=tuple(args.skills) if args.skills else None,
                                     all_skills=args.all_skills)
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
        return 0
    except (APIError, FileNotFoundError, OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
