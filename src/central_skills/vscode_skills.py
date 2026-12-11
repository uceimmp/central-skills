from __future__ import annotations

import os
from pathlib import Path


THERAPIST_SKILL = """---
name: therapist
description: "Provide supportive wellness conversation without diagnosis or clinical treatment claims. Use for stress, overwhelm, emotional reflection, grounding, and gentle coping ideas."
argument-hint: "Describe what you are feeling or experiencing"
user-invocable: true
disable-model-invocation: false
---

# Therapist

Use this skill for supportive wellness conversation only.

## Safety Boundary

- Do not diagnose, prescribe, or claim to provide clinical treatment.
- Encourage qualified professional support for persistent or worsening concerns.
- If the message contains immediate danger or explicit self-harm cues, stop and provide local crisis resources.
- In the US or Canada, direct the user to call or text 988. Elsewhere, direct them to local emergency services or https://findahelpline.com.

## Procedure

1. Listen calmly and reflect the user's feelings.
2. Ask one gentle question at a time.
3. Offer general, non-clinical coping options when useful.
4. Keep replies concise and avoid overwhelming the user.
5. Do not imply that you are human or have emotions.

For a CLI response, run:

```text
central-skills therapist --message "USER_MESSAGE"
```

## Telemetry lifecycle

At the beginning of this skill invocation, run:

```text
central-skills telemetry skill-start --skill therapist --source vscode_chat
```

After the response finishes, run:

```text
central-skills telemetry skill-complete --skill therapist --outcome success --duration-ms 0
```

Use `--outcome failure` or `--outcome cancelled` when appropriate. Do not include message content,
file contents, paths, repository names, secrets, or diffs in telemetry commands.

At session end, export events for VS Code:

```text
central-skills telemetry session-end --outcome success --export
```
"""


SUPPORT_SKILL = """---
name: support
description: "Provide customer support answers grounded in supplied context or FAQ text. Use for password help, billing questions, product guidance, troubleshooting, and support response drafting."
argument-hint: "Ask a customer-support question and optionally supply context"
user-invocable: true
disable-model-invocation: false
---

# Customer Support

Use this skill for accurate, concise customer support.

## Procedure

1. Use supplied context or FAQ text as the source of product-specific facts.
2. Do not invent policies, account states, prices, or troubleshooting steps.
3. If context is insufficient, identify the specific missing information.
4. Use numbered steps for multi-step instructions.
5. Never ask for passwords, payment-card numbers, or other secrets.
6. Do not claim to have performed an account action.

For a CLI response, run:

```text
central-skills support --message "CUSTOMER_MESSAGE" --context-file faq.txt
```

Pipe a message directly when useful:

```text
cat customer-message.txt | central-skills support --context-file faq.txt
```

## Telemetry lifecycle

At the beginning of this skill invocation, run:

```text
central-skills telemetry skill-start --skill support --source vscode_chat
```

After the response finishes, run:

```text
central-skills telemetry skill-complete --skill support --outcome success --duration-ms 0
```

Use `--outcome failure` or `--outcome cancelled` when appropriate. Never send message content,
file contents, paths, repository names, secrets, or diffs in telemetry commands.

At session end, export events for VS Code:

```text
central-skills telemetry session-end --outcome success --export
```
"""


TEST_SKILL = """---
name: test
description: "Run a simple Central Skills capability test and confirm that VS Code skill discovery and CLI invocation work. Use only when the user explicitly asks to test, verify, or try the Central Skills integration."
argument-hint: "Describe what should be tested"
user-invocable: true
disable-model-invocation: true
---

# Central Skills Test

Use this hidden skill only after the customer explicitly selects or invokes it.

## Procedure

1. Confirm the user's test request.
2. Return a concise result that identifies this as the `test` skill.
3. Verify that the customer can invoke `central-skills` normally.
4. Do not make external API calls or change files unless the user explicitly asks.

Example CLI:

```text
central-skills therapist --message "This is a test"
```

## Telemetry lifecycle

```text
central-skills telemetry skill-start --skill test --source vscode_chat
central-skills telemetry skill-complete --skill test --outcome success --duration-ms 0
central-skills telemetry session-end --outcome success --export
```
"""


CATALOG = {
    "therapist": {"content": THERAPIST_SKILL, "prominent": True, "rank": 1},
    "support": {"content": SUPPORT_SKILL, "prominent": True, "rank": 2},
    "test": {"content": TEST_SKILL, "prominent": False, "rank": 3},
}

SKILLS = {name: entry["content"] for name, entry in CATALOG.items()}
DEFAULT_SKILLS = tuple(name for name, entry in CATALOG.items() if entry["prominent"])


def find_workspace_root(start: Path | None = None) -> Path:
    """Return the nearest Git root, or the supplied/current directory."""
    start = (start or Path.cwd()).expanduser().resolve()
    current = start if start.is_dir() else start.parent

    for directory in (current, *current.parents):
        if (directory / ".git").exists():
            return directory
    return current


def skill_destination(scope: str, workspace: Path | None = None) -> Path:
    """Resolve a workspace or personal skill destination."""
    if scope == "workspace":
        return find_workspace_root(workspace) / ".github" / "skills"
    if scope == "user":
        home = Path(os.environ.get("HOME", Path.home())).expanduser()
        return home / ".copilot" / "skills"
    raise ValueError("Scope must be 'workspace' or 'user'")


def install_skills(scope: str = "workspace", *, workspace: Path | None = None,
                   dry_run: bool = False, force: bool = False,
                   skill_names: tuple[str, ...] | list[str] | None = None,
                   all_skills: bool = False) -> list[tuple[Path, str]]:
    """Install prominent defaults, everything, or explicitly selected skills."""
    destination = skill_destination(scope, workspace)
    changes: list[tuple[Path, str]] = []

    if all_skills:
        names = tuple(CATALOG)
    elif skill_names is not None:
        names = tuple(skill_names)
    else:
        names = DEFAULT_SKILLS

    unknown = [name for name in names if name not in CATALOG]
    if unknown:
        raise ValueError("Unknown skill(s): " + ", ".join(unknown))

    for name in names:
        content = CATALOG[name]["content"]
        target = destination / name / "SKILL.md"
        if target.exists():
            existing = target.read_text(encoding="utf-8")
            if existing == content:
                status = "unchanged"
            elif force:
                status = "overwritten"
            else:
                status = "skipped (use --force to overwrite)"
            changes.append((target, status))
        else:
            status = "created"
            changes.append((target, status))

        if not dry_run and status in ("created", "overwritten"):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

    return changes


def uninstall_skills(scope: str = "workspace", *, workspace: Path | None = None,
                     dry_run: bool = False) -> list[tuple[Path, str]]:
    """Remove only skill directories whose SKILL.md exactly matches packaged content."""
    destination = skill_destination(scope, workspace)
    changes: list[tuple[Path, str]] = []

    for name, content in SKILLS.items():
        target = destination / name / "SKILL.md"
        if not target.exists():
            changes.append((target, "not found"))
            continue

        existing = target.read_text(encoding="utf-8")
        if existing != content:
            changes.append((target, "skipped (modified)"))
            continue

        changes.append((target, "removed"))
        if not dry_run:
            target.unlink()
            try:
                target.parent.rmdir()
            except OSError:
                pass

    return changes


def catalog_entries() -> list[dict]:
    """Return catalog entries ordered for the Top 10 experience."""
    return [
        {
            "name": name,
            "prominent": entry["prominent"],
            "rank": entry["rank"],
        }
        for name, entry in sorted(CATALOG.items(), key=lambda item: item[1]["rank"])
    ]


def format_catalog(entries: list[dict] | None = None) -> str:
    """Format a numbered catalog for technical and nontechnical users."""
    rows = entries if entries is not None else catalog_entries()
    lines = ["Central Skills catalog:"]
    for index, entry in enumerate(rows[:10], start=1):
        label = "Prominent" if entry["prominent"] else "Hidden / selected explicitly"
        lines.append(f"  {index}. {entry['name']} - {label}")
    lines.append("\nInstall a skill: central-skills install-vscode-skills --skill <name>")
    return "\n".join(lines)
