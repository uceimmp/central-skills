from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .api import APIError, chat_completion
from .config import load_config, setting
from .prompts import CRISIS_RESPONSE, SUPPORT_SYSTEM_PROMPT, THERAPIST_SYSTEM_PROMPT, needs_crisis_response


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
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _base_parser()
    args = parser.parse_args(argv)

    try:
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
