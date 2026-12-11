import os
import tempfile
import unittest

from central_skills.config import load_config, setting


class ConfigTests(unittest.TestCase):
    def test_load_and_resolve_toml(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".toml") as handle:
            handle.write('model = "test-model"\nbase_url = "https://example.test/v1"\n')
            handle.flush()
            config = load_config(handle.name)
            self.assertEqual(setting(config, None, "model", "CENTRAL_SKILLS_MODEL", "default"), "test-model")

    def test_cli_value_has_precedence(self):
        self.assertEqual(setting({"model": "config-model"}, "cli-model", "model", "CENTRAL_SKILLS_MODEL", "default"), "cli-model")


if __name__ == "__main__":
    unittest.main()
