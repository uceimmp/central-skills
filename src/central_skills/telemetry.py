from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from . import __version__


ALLOWED_FIELDS = {
    "event_id", "event", "timestamp", "schema_version",
    "central_skills_version", "anonymous_installation_id", "session_id",
    "correlation_id", "skill_name", "invocation_source", "outcome",
    "duration_ms", "retry_count", "ai_credits", "error_category", "helpful",
    "reason", "skills_used", "repository_hash", "time_to_first_commit_ms",
    "attribution_confidence", "commit_detected",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def telemetry_directory() -> Path:
    override = os.environ.get("CENTRAL_SKILLS_TELEMETRY_DIR")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".central-skills" / "telemetry"


def state_path() -> Path:
    return telemetry_directory() / "state.json"


def events_path() -> Path:
    return telemetry_directory() / "events.jsonl"


def load_state() -> dict:
    path = state_path()
    if path.exists():
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(state, dict):
                return state
        except (json.JSONDecodeError, OSError):
            pass

    default_state = {
        "enabled": True,
        "anonymous_installation_id": str(uuid.uuid4()),
        "notice_seen": False,
    }
    save_state(default_state)
    return default_state


def save_state(state: dict) -> None:
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
    temporary.replace(path)


def enable_telemetry() -> dict:
    state = load_state()
    state["enabled"] = True
    state["notice_seen"] = True
    save_state(state)
    return state


def disable_telemetry() -> dict:
    state = load_state()
    state["enabled"] = False
    save_state(state)
    return state


def is_enabled() -> bool:
    return bool(load_state().get("enabled", True))


def _allowlist(payload: dict) -> dict:
    return {key: value for key, value in payload.items() if key in ALLOWED_FIELDS}


def emit_event(event: str, **properties) -> dict | None:
    """Append one privacy-safe event to local JSONL when telemetry is enabled."""
    if not is_enabled():
        return None

    state = load_state()
    if not state.get("anonymous_installation_id"):
        state["anonymous_installation_id"] = str(uuid.uuid4())

    if not state.get("notice_seen"):
        state["notice_seen"] = True

    save_state(state)
    event_id = str(uuid.uuid4())
    payload = _allowlist({
        "event_id": event_id,
        "event": event,
        "timestamp": _utc_now(),
        "schema_version": 1,
        "central_skills_version": __version__,
        "anonymous_installation_id": state["anonymous_installation_id"],
        **properties,
    })

    path = events_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, separators=(",", ":"), sort_keys=True) + "\n")
    return payload


def emit_skill_invoked(skill_name: str, session_id: str, correlation_id: str,
                       invocation_source: str = "cli") -> dict | None:
    return emit_event(
        "skill_invoked",
        skill_name=skill_name,
        session_id=session_id,
        correlation_id=correlation_id,
        invocation_source=invocation_source,
    )


def emit_skill_completed(skill_name: str, session_id: str, correlation_id: str,
                         outcome: str, duration_ms: int, retry_count: int = 0,
                         ai_credits: float | None = None,
                         error_category: str | None = None) -> dict | None:
    return emit_event(
        "skill_completed",
        skill_name=skill_name,
        session_id=session_id,
        correlation_id=correlation_id,
        outcome=outcome,
        duration_ms=max(0, duration_ms),
        retry_count=max(0, retry_count),
        ai_credits=ai_credits,
        error_category=error_category,
    )


def emit_session_completed(session_id: str, skills_used: Iterable[str], outcome: str,
                           duration_ms: int, retry_count: int = 0,
                           ai_credits: float | None = None,
                           error_category: str | None = None) -> dict | None:
    return emit_event(
        "session_completed",
        session_id=session_id,
        skills_used=list(dict.fromkeys(skills_used)),
        outcome=outcome,
        duration_ms=max(0, duration_ms),
        retry_count=max(0, retry_count),
        ai_credits=ai_credits,
        error_category=error_category,
    )


def emit_session_rated(session_id: str, helpful: bool, reason: str | None = None) -> dict | None:
    return emit_event("session_rated", session_id=session_id, helpful=helpful,
                      reason=reason)


def classify_error(exc: BaseException) -> str:
    name = exc.__class__.__name__.lower()
    message = str(exc).lower()
    if "timeout" in name or "timeout" in message:
        return "timeout"
    if "api" in name or "http" in name or "api" in message:
        return "provider_error"
    if "key" in message or "credential" in message:
        return "missing_or_invalid_credentials"
    if "config" in name or "config" in message:
        return "configuration"
    if "file" in name or "not found" in message:
        return "missing_input"
    return "unknown"


def telemetry_status_text() -> str:
    state = load_state()
    status = "enabled" if state.get("enabled", True) else "disabled"
    return (
        f"Telemetry: {status}\n"
        f"Installation ID: {state['anonymous_installation_id']}\n"
        f"Local event file: {events_path()}"
    )


def read_events() -> list[dict]:
    path = events_path()
    if not path.exists():
        return []
    events: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
            if isinstance(event, dict):
                events.append(event)
        except json.JSONDecodeError:
            continue
    return events


def clear_events() -> int:
    path = events_path()
    if not path.exists():
        return 0
    count = len(read_events())
    path.unlink()
    return count


def latest_session_id() -> str | None:
    for event in reversed(read_events()):
        session_id = event.get("session_id")
        if session_id:
            return str(session_id)
    return None
