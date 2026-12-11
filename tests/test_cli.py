import contextlib
import io
import unittest

from central_skills.cli import main


class CLITests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
