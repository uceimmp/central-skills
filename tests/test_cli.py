import contextlib
import io
import os
import tempfile
import unittest
from unittest.mock import patch

from central_skills.cli import main
from central_skills.telemetry import read_events


class CLITests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {
            "CENTRAL_SKILLS_TELEMETRY_DIR": self.tempdir.name,
        })
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tempdir.cleanup()

    def test_therapist_crisis_response_is_local(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            exit_code = main(["therapist", "--message", "I want to kill myself"])
        self.assertEqual(exit_code, 0)
        self.assertIn("988", stdout.getvalue())

    def test_empty_message_is_reported(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            exit_code = main(["therapist", "--message", "   "])
        self.assertEqual(exit_code, 1)
        self.assertIn("cannot be empty", stderr.getvalue())

    def test_crisis_session_emits_local_lifecycle_events(self):
        with contextlib.redirect_stdout(io.StringIO()):
            exit_code = main(["therapist", "--message", "I want to kill myself"])
        self.assertEqual(exit_code, 0)

        events = read_events()
        names = [event["event"] for event in events]
        self.assertIn("skill_invoked", names)
        self.assertIn("skill_completed", names)
        self.assertIn("session_completed", names)


if __name__ == "__main__":
    unittest.main()
