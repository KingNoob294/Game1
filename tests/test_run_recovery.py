import tempfile
import unittest
from pathlib import Path

from nick.agent_runtime import AgentRuntimeStore
from nick.run_recovery import AgentRunRecovery, RunRecoveryError


class AgentRunRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "runs.sqlite3"
        self.store = AgentRuntimeStore(self.db_path)
        self.recovery = AgentRunRecovery(self.db_path)

    def tearDown(self):
        self.tmp.cleanup()

    def _running(self):
        run_id = self.store.create_run("QA", "inspect test coverage")
        self.store.start_run(run_id)
        return run_id

    def test_lists_runs_without_exposing_task_or_output(self):
        run_id = self._running()
        rows = self.recovery.list_runs(status="running")
        self.assertEqual(rows[0]["run_id"], run_id)
        self.assertNotIn("task", rows[0])
        self.assertNotIn("output", rows[0])

    def test_explicit_running_run_can_be_marked_interrupted(self):
        run_id = self._running()
        self.assertEqual(self.recovery.mark_interrupted([run_id]), [run_id])
        self.assertEqual(self.store.get_run(run_id)["status"], "failed")
        self.assertIsNotNone(self.store.get_run(run_id)["finished_at"])

    def test_duplicate_ids_are_processed_once(self):
        run_id = self._running()
        self.assertEqual(self.recovery.mark_interrupted([run_id, run_id]), [run_id])

    def test_completed_run_cannot_be_recovered(self):
        run_id = self.store.create_run("QA", "completed task")
        self.store.start_run(run_id)
        self.store.complete_run(run_id, "done")
        with self.assertRaises(RunRecoveryError):
            self.recovery.mark_interrupted([run_id])

    def test_unknown_id_rolls_back_batch(self):
        run_id = self._running()
        with self.assertRaises(RunRecoveryError):
            self.recovery.mark_interrupted([run_id, "missing"])
        self.assertEqual(self.store.get_run(run_id)["status"], "running")

    def test_recovery_input_is_bounded(self):
        with self.assertRaises(ValueError):
            self.recovery.mark_interrupted([])
        with self.assertRaises(ValueError):
            self.recovery.list_runs(limit=0)


if __name__ == "__main__":
    unittest.main()
