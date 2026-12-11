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

If a message includes crisis language, do not send it to an external API. The CLI provides a local crisis response.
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
"""


SKILLS = {
    "therapist": THERAPIST_SKILL,
    "support": SUPPORT_SKILL,
}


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
                   dry_run: bool = False, force: bool = False) -> list[tuple[Path, str]]:
    """Install packaged skills and return (path, status) tuples."""
    destination = skill_destination(scope, workspace)
    changes: list[tuple[Path, str]] = []

    for name, content in SKILLS.items():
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
