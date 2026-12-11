import tempfile
import unittest
from pathlib import Path

from central_skills.vscode_skills import (
    SKILLS,
    install_skills,
    uninstall_skills,
)


class VSCodeSkillsTests(unittest.TestCase):
    def test_workspace_install_and_uninstall(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()

            changes = install_skills("workspace", workspace=root)

            self.assertEqual(len(changes), 2)
            for name in SKILLS:
                target = root / ".github" / "skills" / name / "SKILL.md"
                self.assertTrue(target.exists())
                self.assertIn("name:", target.read_text(encoding="utf-8"))

            changes = uninstall_skills("workspace", workspace=root)
            self.assertTrue(all(status == "removed" for _, status in changes))
            self.assertFalse((root / ".github" / "skills" / "therapist").exists())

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


if __name__ == "__main__":
    unittest.main()
