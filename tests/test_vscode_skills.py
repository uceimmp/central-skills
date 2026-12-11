import tempfile
import unittest
from pathlib import Path

from central_skills.vscode_skills import (
    DEFAULT_SKILLS,
    SKILLS,
    catalog_entries,
    install_skills,
    uninstall_skills,
)


class VSCodeSkillsTests(unittest.TestCase):
    def test_workspace_install_and_uninstall(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()

            changes = install_skills("workspace", workspace=root)

            self.assertEqual(len(changes), len(DEFAULT_SKILLS))
            for name in DEFAULT_SKILLS:
                target = root / ".github" / "skills" / name / "SKILL.md"
                self.assertTrue(target.exists())
                self.assertIn("name:", target.read_text(encoding="utf-8"))

            changes = uninstall_skills("workspace", workspace=root)
            removed = [status for _, status in changes if status == "removed"]
            self.assertEqual(len(removed), len(DEFAULT_SKILLS))

    def test_existing_modified_file_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            target = root / ".github" / "skills" / "therapist" / "SKILL.md"
            target.parent.mkdir(parents=True)
            target.write_text("custom content", encoding="utf-8")

            changes = install_skills("workspace", workspace=root)

            skipped = [item for item in changes if item[0] == target.resolve()]
            self.assertIn("skipped", skipped[0][1])
            self.assertEqual(target.read_text(encoding="utf-8"), "custom content")

    def test_dry_run_does_not_create_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()

            install_skills("workspace", workspace=root, dry_run=True)

            self.assertFalse((root / ".github").exists())

    def test_catalog_has_hidden_test_skill(self):
        entries = catalog_entries()
        test_entry = next(entry for entry in entries if entry["name"] == "test")
        self.assertFalse(test_entry["prominent"])

    def test_install_all_includes_hidden_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()

            changes = install_skills("workspace", workspace=root, all_skills=True)

            self.assertEqual(len(changes), len(SKILLS))
            self.assertTrue((root / ".github" / "skills" / "test" / "SKILL.md").exists())

    def test_install_specific_hidden_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()

            changes = install_skills("workspace", workspace=root, skill_names=("test",))

            self.assertEqual(len(changes), 1)
            self.assertTrue((root / ".github" / "skills" / "test" / "SKILL.md").exists())
            self.assertFalse((root / ".github" / "skills" / "therapist").exists())

    def test_unknown_skill_is_rejected(self):
        with self.assertRaises(ValueError):
            install_skills("workspace", skill_names=("missing",))


if __name__ == "__main__":
    unittest.main()
