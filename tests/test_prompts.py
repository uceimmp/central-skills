import unittest

from central_skills.prompts import needs_crisis_response


class CrisisResponseTests(unittest.TestCase):
    def test_detects_explicit_self_harm_term(self):
        self.assertTrue(needs_crisis_response("I want to hurt myself"))

    def test_allows_general_wellness_message(self):
        self.assertFalse(needs_crisis_response("I have been stressed about work"))


if __name__ == "__main__":
    unittest.main()
