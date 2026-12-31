import subprocess
import tempfile
import unittest
from pathlib import Path

from nick.change_validation import WorkspaceChangeValidator


class WorkspaceChangeValidatorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "src").mkdir()
        (self.root / "src" / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run([
            "git", "-c", "user.name=NICK Test", "-c",
            "user.email=nick-test@example.invalid", "commit", "-qm", "baseline",
        ], cwd=self.root, check=True)

    def tearDown(self):
        self.temp.cleanup()

    def test_clean_workspace_passes_and_reports_scope_state(self):
        result = WorkspaceChangeValidator(self.root).validate()
        self.assertTrue(result["available"])
        self.assertTrue(result["passed"])
        self.assertEqual(result["changed_count"], 0)
        self.assertFalse(result["scope_checked"])
        self.assertEqual(result["scope_status"], "not_configured")

    def test_out_of_scope_change_is_reported_when_host_configures_scope(self):
        (self.root / "src" / "module.py").write_text("VALUE = 2\n", encoding="utf-8")
        result = WorkspaceChangeValidator(self.root, allowed_paths=("docs/",)).validate()
        self.assertFalse(result["passed"])
        self.assertTrue(result["scope_checked"])
        self.assertTrue(any("out-of-scope change: src/module.py" in item
                            for item in result["findings"]))

    def test_in_scope_change_passes(self):
        (self.root / "src" / "module.py").write_text("VALUE = 2\n", encoding="utf-8")
        result = WorkspaceChangeValidator(self.root, allowed_paths=("src/",)).validate()
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["changed_paths"][0]["path"], "src/module.py")

    def test_secret_like_and_protected_paths_are_flagged(self):
        (self.root / "credentials.json").write_text("not-a-real-secret", encoding="utf-8")
        result = WorkspaceChangeValidator(self.root).validate()
        self.assertFalse(result["passed"])
        self.assertTrue(any("secret-like path changed" in item for item in result["findings"]))

    def test_symlink_change_is_flagged(self):
        (self.root / "linked.py").symlink_to(self.root / "src" / "module.py")
        result = WorkspaceChangeValidator(self.root).validate()
        self.assertFalse(result["passed"])
        self.assertTrue(any("symlink path changed" in item for item in result["findings"]))

    def test_scope_configuration_rejects_parent_traversal(self):
        with self.assertRaises(ValueError):
            WorkspaceChangeValidator(self.root, allowed_paths=("../outside",))

    def test_changed_path_limit_fails_closed(self):
        (self.root / "one.txt").write_text("1", encoding="utf-8")
        (self.root / "two.txt").write_text("2", encoding="utf-8")
        result = WorkspaceChangeValidator(self.root, max_changed_paths=1).validate()
        self.assertFalse(result["passed"])
        self.assertTrue(result["truncated"])


if __name__ == "__main__":
    unittest.main()
