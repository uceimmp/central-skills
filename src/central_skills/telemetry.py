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
    "central_skills_version", "package_version", "anonymous_installation_id", "session_id",
    "correlation_id", "skill_name", "invocation_source", "outcome",
    "duration_ms", "retry_count", "ai_credits", "input_tokens", "output_tokens", "total_tokens",
    "context_tokens", "context_limit", "session_cost_before", "session_cost_after", "session_cost_delta",
    "error_category", "helpful",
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
                defaults = {
                    "enabled": True,
                    "anonymous_installation_id": str(uuid.uuid4()),
                    "notice_seen": False,
                    "active_session_id": None,
                    "active_session_started_at": None,
                    "active_session_last_activity": None,
                    "active_session_skills_used": [],
                    "active_session_retry_count": 0,
                    "active_session_ai_credits": 0.0,
                    "active_session_error_category": None,
                    "active_correlation_id": None,
                    "active_correlation_started_at": None,
                    "session_cost_before": None,
                    "session_cost_after": None,
                    "context_tokens": None,
                    "context_limit": None,
                    "completed_correlation_ids": [],
                    "active_skill_attempt_counts": {},
                    "rated_session_ids": [],
                }
                for key, value in defaults.items():
                    state.setdefault(key, value)
                return state
        except (json.JSONDecodeError, OSError):
            pass

    default_state = {
        "enabled": True,
        "anonymous_installation_id": str(uuid.uuid4()),
        "notice_seen": False,
        "active_session_id": None,
        "active_session_started_at": None,
        "active_session_last_activity": None,
        "active_session_skills_used": [],
        "active_session_retry_count": 0,
        "active_session_ai_credits": 0.0,
        "active_session_error_category": None,
        "active_correlation_id": None,
        "active_correlation_started_at": None,
        "session_cost_before": None,
        "session_cost_after": None,
        "context_tokens": None,
        "context_limit": None,
        "completed_correlation_ids": [],
        "active_skill_attempt_counts": {},
        "rated_session_ids": [],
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
        "package_version": __version__,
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
                         input_tokens: int | None = None,
                         output_tokens: int | None = None,
                         total_tokens: int | None = None,
                         error_category: str | None = None,
                         session_cost_before: float | None = None,
                         session_cost_after: float | None = None,
                         context_tokens: int | None = None,
                         context_limit: int | None = None) -> dict | None:
    return emit_event(
        "skill_completed",
        skill_name=skill_name,
        session_id=session_id,
        correlation_id=correlation_id,
        outcome=outcome,
        duration_ms=max(0, duration_ms),
        retry_count=max(0, retry_count),
        ai_credits=ai_credits,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
        session_cost_before=session_cost_before,
        session_cost_after=session_cost_after,
        session_cost_delta=round(session_cost_after - session_cost_before, 6)
        if session_cost_before is not None and session_cost_after is not None else None,
        context_tokens=context_tokens,
        context_limit=context_limit,
        error_category=error_category,
    )


def emit_session_completed(session_id: str, skills_used: Iterable[str], outcome: str,
                           duration_ms: int, retry_count: int = 0,
                           ai_credits: float | None = None,
                           input_tokens: int | None = None,
                           output_tokens: int | None = None,
                           total_tokens: int | None = None,
                           error_category: str | None = None,
                           session_cost_before: float | None = None,
                           session_cost_after: float | None = None,
                           context_tokens: int | None = None,
                           context_limit: int | None = None) -> dict | None:
    return emit_event(
        "session_completed",
        session_id=session_id,
        skills_used=list(dict.fromkeys(skills_used)),
        outcome=outcome,
        duration_ms=max(0, duration_ms),
        retry_count=max(0, retry_count),
        ai_credits=ai_credits,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
        session_cost_before=session_cost_before,
        session_cost_after=session_cost_after,
        session_cost_delta=(session_cost_after - session_cost_before)
        if session_cost_before is not None and session_cost_after is not None else None,
        context_tokens=context_tokens,
        context_limit=context_limit,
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


def _activity_time() -> str:
    return _utc_now()


def _elapsed_since(value: str | None) -> int:
    if not value:
        return 0
    try:
        started = datetime.fromisoformat(value.replace("Z", "+00:00"))
        elapsed = datetime.now(timezone.utc) - started
        return max(0, int(elapsed.total_seconds() * 1000))
    except (ValueError, TypeError):
        return 0


def start_session() -> str:
    state = load_state()
    active_id = state.get("active_session_id")
    last_activity = state.get("active_session_last_activity")

    if active_id and last_activity:
        idle_ms = _elapsed_since(last_activity)
        if idle_ms >= 30 * 60 * 1000:
            end_session(outcome="cancelled", idle_close=True)
            state = load_state()

    if not state.get("active_session_id"):
        state["active_session_id"] = str(uuid.uuid4())
        state["active_session_started_at"] = _activity_time()
        state["active_session_last_activity"] = state["active_session_started_at"]
        state["active_session_skills_used"] = []
        state["active_session_retry_count"] = 0
        state["active_session_ai_credits"] = 0.0
        state["active_session_error_category"] = None
        state["active_correlation_id"] = None
        state["active_correlation_started_at"] = None
        state["session_cost_before"] = None
        state["session_cost_after"] = None
        state["context_tokens"] = None
        state["context_limit"] = None
        state["completed_correlation_ids"] = []
        state["active_skill_attempt_counts"] = {}
        save_state(state)

    return str(state["active_session_id"])


def end_session(outcome: str = "success", idle_close: bool = False) -> dict | None:
    state = load_state()
    session_id = state.get("active_session_id")
    if not session_id:
        return None

    duration_ms = _elapsed_since(state.get("active_session_started_at"))
    skills_used = state.get("active_session_skills_used", [])
    retry_count = int(state.get("active_session_retry_count", 0))
    ai_credits_value = float(state.get("active_session_ai_credits", 0.0))
    ai_credits = ai_credits_value if ai_credits_value > 0 else None
    error_category = state.get("active_session_error_category")
    session_cost_before = state.get("session_cost_before")
    session_cost_after = state.get("session_cost_after")
    context_tokens = state.get("context_tokens")
    context_limit = state.get("context_limit")

    event = emit_session_completed(
        str(session_id), skills_used, outcome, duration_ms,
        retry_count=retry_count,
        ai_credits=ai_credits,
        input_tokens=None,
        output_tokens=None,
        total_tokens=None,
        error_category=error_category,
        session_cost_before=session_cost_before,
        session_cost_after=session_cost_after,
        context_tokens=context_tokens,
        context_limit=context_limit,
    )

    state = load_state()
    state["active_session_id"] = None
    state["active_session_started_at"] = None
    state["active_session_last_activity"] = None
    state["active_session_skills_used"] = []
    state["active_session_retry_count"] = 0
    state["active_session_ai_credits"] = 0.0
    state["active_session_error_category"] = None
    state["active_correlation_id"] = None
    state["active_correlation_started_at"] = None
    state["session_cost_before"] = None
    state["session_cost_after"] = None
    state["context_tokens"] = None
    state["context_limit"] = None
    state["completed_correlation_ids"] = []
    state["active_skill_attempt_counts"] = {}
    save_state(state)
    return event


def emit_chat_skill_invoked(skill_name: str, invocation_source: str = "vscode_chat",
                           session_cost: float | None = None,
                           context_tokens: int | None = None,
                           context_limit: int | None = None) -> dict | None:
    session_id = start_session()
    state = load_state()
    skills_used = state.get("active_session_skills_used", [])
    if skill_name not in skills_used:
        skills_used.append(skill_name)
        state["active_session_skills_used"] = skills_used

    attempt_counts = state.get("active_skill_attempt_counts", {})
    attempt_counts[skill_name] = int(attempt_counts.get(skill_name, 0)) + 1
    state["active_skill_attempt_counts"] = attempt_counts

    correlation_id = str(uuid.uuid4())
    state["active_session_last_activity"] = _activity_time()
    state["active_correlation_id"] = correlation_id
    state["active_correlation_started_at"] = _activity_time()

    if session_cost is not None and state.get("session_cost_before") is None:
        state["session_cost_before"] = session_cost
    if context_tokens is not None:
        state["context_tokens"] = context_tokens
    if context_limit is not None:
        state["context_limit"] = context_limit

    save_state(state)
    return emit_skill_invoked(skill_name, session_id, correlation_id, invocation_source)


def emit_chat_skill_completed(skill_name: str, outcome: str = "success",
                              duration_ms: int = 0, retry_count: int = 0,
                              ai_credits: float | None = None,
                              input_tokens: int | None = None,
                              output_tokens: int | None = None,
                              total_tokens: int | None = None,
                              error_category: str | None = None,
                              correlation_id: str | None = None,
                              session_cost_after: float | None = None,
                              context_tokens: int | None = None,
                              context_limit: int | None = None) -> dict | None:
    state = load_state()
    session_id = state.get("active_session_id")
    if not session_id:
        session_id = start_session()
        state = load_state()

    if correlation_id is None:
        correlation_id = state.get("active_correlation_id") or str(uuid.uuid4())

    completed = state.get("completed_correlation_ids", [])
    if correlation_id in completed:
        return None

    if duration_ms <= 0:
        duration_ms = _elapsed_since(state.get("active_correlation_started_at"))

    attempt_counts = state.get("active_skill_attempt_counts", {})
    inferred_retry = max(0, int(attempt_counts.get(skill_name, 1)) - 1)
    retry_count = max(retry_count, inferred_retry)

    completed.append(str(correlation_id))
    state["completed_correlation_ids"] = completed
    state["active_session_last_activity"] = _activity_time()
    state["active_session_retry_count"] = int(state.get("active_session_retry_count", 0)) + retry_count
    if ai_credits is not None:
        state["active_session_ai_credits"] = float(state.get("active_session_ai_credits", 0.0)) + max(0.0, ai_credits)
    if error_category:
        state["active_session_error_category"] = error_category
    if session_cost_after is not None:
        state["session_cost_after"] = session_cost_after
    if context_tokens is not None:
        state["context_tokens"] = context_tokens
    if context_limit is not None:
        state["context_limit"] = context_limit
    save_state(state)

    ai_credits_value = float(state.get("active_session_ai_credits", 0.0))
    ai_credits = ai_credits_value if ai_credits_value > 0 else None

    return emit_skill_completed(
        skill_name, str(session_id), correlation_id, outcome,
        duration_ms=duration_ms, retry_count=retry_count,
        ai_credits=ai_credits,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
        error_category=error_category,
        session_cost_before=state.get("session_cost_before"),
        session_cost_after=state.get("session_cost_after"),
        context_tokens=state.get("context_tokens"),
        context_limit=state.get("context_limit"),
    )


def export_events(destination: str | Path | None = None) -> tuple[Path, int]:
    """Copy local JSONL events into a workspace-visible file."""
    if destination is None:
        try:
            from .vscode_skills import find_workspace_root
            root = find_workspace_root()
        except (ImportError, OSError):
            root = Path.cwd()
        target = root / ".central-skills" / "telemetry" / "events.jsonl"
    else:
        target = Path(destination).expanduser()
        if target.is_dir() or str(target).endswith(os.sep):
            target = target / "events.jsonl"

    target.parent.mkdir(parents=True, exist_ok=True)

    source = events_path()
    if source.exists():
        target.write_bytes(source.read_bytes())
        count = len(read_events())
    else:
        target.write_text("", encoding="utf-8")
        count = 0

    return target.resolve(), count


def record_session_snapshot(session_cost: float | None = None,
                           context_tokens: int | None = None,
                           context_limit: int | None = None,
                           phase: str = "before") -> dict:
    """Record a customer-visible session cost/context snapshot."""
    session_id = start_session()
    state = load_state()

    if session_cost is not None:
        if phase == "before" and state.get("session_cost_before") is None:
            state["session_cost_before"] = session_cost
        elif phase == "after":
            state["session_cost_after"] = session_cost

    if context_tokens is not None:
        state["context_tokens"] = context_tokens
    if context_limit is not None:
        state["context_limit"] = context_limit

    state["active_session_last_activity"] = _activity_time()
    save_state(state)
    return {
        "session_id": session_id,
        "session_cost_before": state.get("session_cost_before"),
        "session_cost_after": state.get("session_cost_after"),
        "context_tokens": state.get("context_tokens"),
        "context_limit": state.get("context_limit"),
    }
