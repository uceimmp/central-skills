import json
import os
import tempfile
import unittest
from unittest.mock import patch

from central_skills.telemetry import (
    clear_events,
    disable_telemetry,
    emit_skill_completed,
    emit_skill_invoked,
    enable_telemetry,
    emit_chat_skill_completed,
    emit_chat_skill_invoked,
    end_session,
    export_events,
    latest_session_id,
    read_events,
    telemetry_status_text,
    install_git_hook,
    uninstall_git_hook,
    record_git_commit,
)


class TelemetryTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {
            "CENTRAL_SKILLS_TELEMETRY_DIR": self.tempdir.name,
        })
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tempdir.cleanup()

    def test_default_state_is_enabled(self):
        self.assertIn("enabled", telemetry_status_text())

    def test_disable_prevents_events(self):
        disable_telemetry()
        result = emit_skill_invoked("support", "session-1", "correlation-1")
        self.assertIsNone(result)
        self.assertEqual(read_events(), [])

    def test_enable_and_allowlisted_event(self):
        enable_telemetry()
        payload = emit_skill_invoked("support", "session-1", "correlation-1")
        self.assertIsNotNone(payload)
        self.assertEqual(payload["event"], "skill_invoked")
        self.assertEqual(payload["session_id"], "session-1")
        self.assertEqual(payload["anonymous_installation_id"], payload["anonymous_installation_id"])

        completed = emit_skill_completed(
            "support", "session-1", "correlation-1", "success", 100,
            retry_count=1, ai_credits=0.25,
        )
        self.assertEqual(completed["duration_ms"], 100)
        self.assertEqual(completed["retry_count"], 1)
        self.assertEqual(completed["ai_credits"], 0.25)

    def test_events_are_jsonl_and_sensitive_fields_are_not_present(self):
        enable_telemetry()
        emit_skill_completed(
            "support", "session-secret", "correlation-secret", "failure", 50,
            error_category="provider_error",
        )
        events = read_events()
        self.assertEqual(len(events), 1)

        serialized = json.dumps(events[0])
        self.assertNotIn("prompt", serialized.lower())
        self.assertNotIn("response", serialized.lower())
        self.assertNotIn("code", serialized.lower())
        self.assertEqual(latest_session_id(), "session-secret")

    def test_clear_events(self):
        enable_telemetry()
        emit_skill_invoked("therapist", "session-1", "correlation-1")
        self.assertEqual(clear_events(), 1)
        self.assertEqual(read_events(), [])

    def test_chat_skill_session_lifecycle(self):
        enable_telemetry()
        invoked = emit_chat_skill_invoked("support", "vscode_chat")
        completed = emit_chat_skill_completed(
            "support", "success", duration_ms=250,
            retry_count=1, ai_credits=0.25,
        )

        self.assertEqual(invoked["invocation_source"], "vscode_chat")
        self.assertEqual(invoked["session_id"], completed["session_id"])
        self.assertEqual(completed["package_version"], completed["central_skills_version"])

        ended = end_session("success")
        self.assertIsNotNone(ended)
        self.assertIn("support", ended["skills_used"])

    def test_export_events_to_custom_file(self):
        enable_telemetry()
        emit_skill_invoked("support", "session-1", "correlation-1")

        with tempfile.TemporaryDirectory() as tmp:
            destination = os.path.join(tmp, "events.jsonl")
            target, count = export_events(destination)
            self.assertEqual(count, 1)
            self.assertTrue(target.exists())
            self.assertIn("skill_invoked", target.read_text(encoding="utf-8"))

    def test_chat_completion_is_exactly_once_and_measures_duration(self):
        enable_telemetry()
        invoked = emit_chat_skill_invoked("support", "vscode_chat")

        import time
        time.sleep(0.02)

        completed = emit_chat_skill_completed("support", "success")
        duplicate = emit_chat_skill_completed("support", "success")

        self.assertIsNotNone(completed)
        self.assertIsNone(duplicate)
        self.assertGreater(completed["duration_ms"], 0)
        self.assertEqual(invoked["session_id"], completed["session_id"])

    def test_session_cost_and_context_delta(self):
        enable_telemetry()
        emit_chat_skill_invoked(
            "support", "vscode_chat", session_cost=1.5,
            context_tokens=39000, context_limit=1000000,
        )
        completed = emit_chat_skill_completed(
            "support", "success", session_cost_after=1.65,
            input_tokens=420, output_tokens=180, total_tokens=600,
        )

        self.assertEqual(completed["session_cost_before"], 1.5)
        self.assertEqual(completed["session_cost_after"], 1.65)
        self.assertAlmostEqual(completed["session_cost_delta"], 0.15)
        self.assertEqual(completed["context_tokens"], 39000)
        self.assertEqual(completed["context_limit"], 1000000)
        self.assertEqual(completed["total_tokens"], 600)

    def test_git_hook_and_commit_attribution(self):
        enable_telemetry()
        with tempfile.TemporaryDirectory() as tmp:
            import subprocess
            subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
            old_cwd = os.getcwd()
            os.chdir(tmp)

            hook = install_git_hook(tmp)
            self.assertTrue(hook.exists())
            self.assertIn("CENTRAL-SKILLS TELEMETRY", hook.read_text(encoding="utf-8"))

            invoked = emit_chat_skill_invoked("support", "vscode_chat")
            end_session("success")

            event = record_git_commit(tmp)
            self.assertIsNotNone(event)
            self.assertEqual(event["event"], "git_commit_detected")
            self.assertEqual(event["session_id"], invoked["session_id"])
            self.assertTrue(event["commit_detected"])
            self.assertTrue(uninstall_git_hook(tmp))
            os.chdir(old_cwd)


if __name__ == "__main__":
    unittest.main()
