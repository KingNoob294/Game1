import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nick.agents import get_agent_profile
from nick.agent_runtime import CapabilityDenied
from nick.local_tools import (
    FixedGodotTestRunner, FixedPythonTestRunner, LocalToolError, WorkspaceDiffInspector,
    WorkspaceReader, WorkspaceWriter,
    create_local_tool_broker,
)


class LocalToolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "tests").mkdir()
        (self.root / "src").mkdir()
        (self.root / "project.godot").write_text("[application]\\nconfig/name=\\\"NICK Test\\\"\\n", encoding="utf-8")
        (self.root / "tests" / "test_simulation.gd").write_text("extends SceneTree\\nfunc _initialize(): quit(0)\\n", encoding="utf-8")
        (self.root / "tests" / "test_sample.py").write_text(
            "import unittest\nclass Sample(unittest.TestCase):\n"
            " def test_ok(self): self.assertEqual(2 + 2, 4)\n", encoding="utf-8"
        )
        (self.root / "notes.txt").write_text("abcdef", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_workspace_read_is_bounded(self):
        result = WorkspaceReader(self.root, max_read_bytes=3).read("notes.txt")
        self.assertEqual(result["content"], "abc")
        self.assertTrue(result["truncated"])
        self.assertEqual(result["bytes_read"], 3)

    def test_workspace_list_returns_sorted_metadata(self):
        result = WorkspaceReader(self.root).list(".")
        self.assertEqual([item["name"] for item in result], ["notes.txt", "project.godot", "src", "tests"])

    def test_absolute_and_escape_paths_are_rejected(self):
        reader = WorkspaceReader(self.root)
        with self.assertRaises(LocalToolError):
            reader.read(str(self.root / "notes.txt"))
        outside = self.root.parent / (self.root.name + "-outside.txt")
        outside.write_text("outside", encoding="utf-8")
        try:
            (self.root / "escape.txt").symlink_to(outside)
            with self.assertRaises(LocalToolError):
                reader.read("escape.txt")
        finally:
            outside.unlink(missing_ok=True)

    def test_workspace_reader_rejects_internal_symlink_to_other_file(self):
        restricted = self.root / "restricted.txt"
        restricted.write_text("PRIVATE", encoding="utf-8")
        (self.root / "src" / "alias.txt").symlink_to(restricted)
        with self.assertRaises(LocalToolError):
            WorkspaceReader(self.root).read("src/alias.txt")

    def test_fixed_test_runner_runs_only_unittest_discovery(self):
        result = FixedPythonTestRunner(self.root).run(timeout_seconds=10)
        self.assertTrue(result["passed"], result["output"])
        self.assertFalse(result["timed_out"])
        self.assertEqual(result["returncode"], 0)


    def test_writer_creates_and_updates_with_hash_precondition(self):
        writer = WorkspaceWriter(self.root)
        created = writer.write("src/new_module.py", "VALUE = 1\\n", create=True)
        self.assertTrue(created["created"])
        target = self.root / "src" / "new_module.py"
        self.assertEqual(target.read_text(encoding="utf-8"), "VALUE = 1\\n")
        old_hash = hashlib.sha256(target.read_bytes()).hexdigest()
        updated = writer.write("src/new_module.py", "VALUE = 2\\n",
                               expected_sha256=old_hash, create=False)
        self.assertFalse(updated["created"])
        self.assertEqual(target.read_text(encoding="utf-8"), "VALUE = 2\\n")

    def test_writer_rejects_hash_mismatch_and_create_collision(self):
        writer = WorkspaceWriter(self.root)
        with self.assertRaises(LocalToolError):
            writer.write("notes.txt", "changed", expected_sha256="0" * 64)
        with self.assertRaises(LocalToolError):
            writer.write("notes.txt", "new", create=True)
        self.assertEqual((self.root / "notes.txt").read_text(encoding="utf-8"), "abcdef")

    def test_writer_rejects_traversal_symlink_and_protected_paths(self):
        writer = WorkspaceWriter(self.root)
        with self.assertRaises(LocalToolError):
            writer.write("../outside.py", "x", create=True)
        with self.assertRaises(LocalToolError):
            writer.write(".nick/state.py", "x", create=True)
        with self.assertRaises(LocalToolError):
            writer.write("settings/.env", "SECRET=x", create=True)
        outside = self.root.parent / (self.root.name + "-external.py")
        outside.write_text("SAFE = True", encoding="utf-8")
        try:
            (self.root / "link.py").symlink_to(outside)
            with self.assertRaises(LocalToolError):
                writer.write("link.py", "OVERWRITTEN = True", create=True)
            with self.assertRaises(LocalToolError):
                writer.write("link.py", "OVERWRITTEN = True",
                             expected_sha256=hashlib.sha256(outside.read_bytes()).hexdigest())
            self.assertEqual(outside.read_text(encoding="utf-8"), "SAFE = True")
        finally:
            outside.unlink(missing_ok=True)

    def test_writer_rejects_binary_extension_and_oversized_content(self):
        writer = WorkspaceWriter(self.root, max_write_bytes=4)
        with self.assertRaises(LocalToolError):
            writer.write("image.png", "data", create=True)
        with self.assertRaises(LocalToolError):
            writer.write("src/large.py", "12345", create=True)

    def test_writer_requires_explicit_create_or_update_precondition(self):
        writer = WorkspaceWriter(self.root)
        with self.assertRaises(LocalToolError):
            writer.write("src/new.py", "x")
        with self.assertRaises(LocalToolError):
            writer.write("notes.txt", "x", expected_sha256=None, create=False)

    def test_broker_write_is_role_scoped(self):
        broker = create_local_tool_broker(self.root)
        result = broker.invoke(get_agent_profile("DEVELOPER"), "workspace.write",
                               path="src/agent.py", content="PASS = True\\n", create=True)
        self.assertTrue(result["created"])
        with self.assertRaises(CapabilityDenied):
            broker.invoke(get_agent_profile("QA"), "workspace.write",
                          path="src/blocked.py", content="x", create=True)
        self.assertEqual(broker.audit_events[-1].status, "denied")


    def test_fixed_godot_runner_invokes_only_fixed_core_script(self):
        with patch("nick.local_tools.shutil.which", return_value="/usr/bin/godot"), \
             patch("nick.local_tools.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = b"PASS: Godot core simulation tests\n"
            result = FixedGodotTestRunner(self.root).run(timeout_seconds=15)
        self.assertTrue(result["passed"], result)
        args = run.call_args.args[0]
        self.assertEqual(args, [
            "/usr/bin/godot", "--headless", "--path", str(self.root),
            "--script", "res://tests/test_simulation.gd",
        ])
        self.assertFalse(run.call_args.kwargs["shell"])

    def test_godot_runner_reports_missing_executable_and_bounds_output(self):
        with patch("nick.local_tools.shutil.which", return_value=None):
            missing = FixedGodotTestRunner(self.root).run()
        self.assertFalse(missing["available"])
        with patch("nick.local_tools.shutil.which", return_value="/usr/bin/godot"), \
             patch("nick.local_tools.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = b"x" * 2_000
            clipped = FixedGodotTestRunner(self.root, max_output_bytes=1_024).run()
        self.assertTrue(clipped["truncated"])
        self.assertEqual(clipped["bytes_returned"], 1_024)

    def test_godot_runner_reports_timeout(self):
        with patch("nick.local_tools.shutil.which", return_value="/usr/bin/godot"), \
             patch("nick.local_tools.subprocess.run", side_effect=subprocess.TimeoutExpired(
                 cmd="godot", timeout=1, output=b"partial")):
            result = FixedGodotTestRunner(self.root).run(timeout_seconds=1)
        self.assertTrue(result["timed_out"])
        self.assertFalse(result["passed"])

    def test_godot_test_capability_is_role_scoped(self):
        with patch("nick.local_tools.shutil.which", return_value="/usr/bin/godot"), \
             patch("nick.local_tools.subprocess.run") as run:
            broker = create_local_tool_broker(self.root)
            run.return_value.returncode = 0
            run.return_value.stdout = b"PASS"
            result = broker.invoke(get_agent_profile("QA"), "godot.test")
        self.assertTrue(result["passed"])
        with self.assertRaises(CapabilityDenied):
            broker.invoke(get_agent_profile("RESEARCH"), "godot.test")

    def test_workspace_diff_is_bounded_read_only_and_reports_untracked(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "add", "notes.txt"], cwd=self.root, check=True)
        subprocess.run([
            "git", "-c", "user.name=NICK Test", "-c",
            "user.email=nick-test@example.invalid", "commit", "-qm", "baseline",
        ], cwd=self.root, check=True)
        (self.root / "notes.txt").write_text("changed content", encoding="utf-8")
        untracked = self.root / "src" / "new_module.py"
        untracked.write_text("UNTRACKED_SECRET_MARKER = True", encoding="utf-8")

        result = WorkspaceDiffInspector(self.root).inspect()
        self.assertTrue(result["available"], result)
        self.assertTrue(result["tracked_diff_included"])
        self.assertTrue(result["untracked_files_listed_only"])
        self.assertIn("notes.txt", result["output"])
        self.assertIn("new_module.py", result["output"])
        self.assertIn("-abcdef", result["output"])
        self.assertIn("+changed content", result["output"])
        self.assertNotIn("UNTRACKED_SECRET_MARKER", result["output"])
        self.assertLessEqual(result["bytes_returned"], 32_000)

    def test_workspace_diff_output_limit_is_enforced(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "add", "notes.txt"], cwd=self.root, check=True)
        subprocess.run([
            "git", "-c", "user.name=NICK Test", "-c",
            "user.email=nick-test@example.invalid", "commit", "-qm", "baseline",
        ], cwd=self.root, check=True)
        (self.root / "notes.txt").write_text("x" * 8_000, encoding="utf-8")
        result = WorkspaceDiffInspector(self.root, max_output_bytes=1_024).inspect()
        self.assertTrue(result["available"], result)
        self.assertTrue(result["truncated"])
        self.assertLessEqual(result["bytes_returned"], 1_024)

    def test_broker_checks_profile_capabilities(self):
        broker = create_local_tool_broker(self.root)
        result = broker.invoke(get_agent_profile("QA"), "workspace.read", path="notes.txt")
        self.assertEqual(result["content"], "abcdef")
        with self.assertRaises(CapabilityDenied):
            broker.invoke(get_agent_profile("RESEARCH"), "tests.run")
        self.assertEqual(broker.audit_events[-1].status, "denied")


if __name__ == "__main__":
    unittest.main()
