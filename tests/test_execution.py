"""Tests for the bounded NICK execution runner."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from nick.execution import ExecutionError, run_checks


class ExecutionTests(unittest.TestCase):
    def test_runs_only_fixed_commands_without_shell(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("nick.execution.subprocess.run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = "ok"
                run.return_value.stderr = ""
                results = run_checks(root, include_godot=False)
            self.assertEqual([r.status for r in results], ["PASS", "PASS", "PASS"])
            self.assertEqual(run.call_count, 3)
            for call in run.call_args_list:
                self.assertIs(call.kwargs["shell"], False)
                self.assertEqual(call.kwargs["cwd"], str(root.resolve()))
                self.assertIsInstance(call.args[0], list)

    def test_rejects_invalid_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ExecutionError):
                run_checks(tmp, timeout=0)

    def test_rejects_missing_workspace(self):
        with self.assertRaises(ExecutionError):
            run_checks(Path(tempfile.gettempdir()) / "nick-workspace-does-not-exist")

    def test_timeout_is_reported(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            with patch("nick.execution.subprocess.run", side_effect=subprocess.TimeoutExpired(["python"], 1)):
                results = run_checks(tmp, include_godot=False)
            self.assertTrue(all(r.status == "TIMEOUT" for r in results))


if __name__ == "__main__":
    unittest.main()
