import tempfile
import unittest
from pathlib import Path

from nick.agent_operations import AgentOperations
from nick.agent_runtime import AgentRuntimeStore
from nick.run_recovery import RunRecoveryError
from nick.team_engine import TeamEngine


class AgentOperationsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "agents.sqlite3"
        self.store = AgentRuntimeStore(self.db)
        self.ops = AgentOperations(self.db)

    def tearDown(self):
        self.tmp.cleanup()

    def _running(self):
        run_id = self.store.create_run("QA", "private task")
        self.store.start_run(run_id)
        return run_id

    def test_snapshot_and_run_list_share_runtime_database(self):
        run_id = self._running()
        snapshot = self.ops.snapshot()
        self.assertEqual(snapshot["counts"]["running"], 1)
        rows = self.ops.list_runs(status="running")
        self.assertEqual(rows[0]["run_id"], run_id)
        self.assertNotIn("task", rows[0])
        self.assertNotIn("output", rows[0])

    def test_recovery_requires_explicit_ids_and_updates_shared_state(self):
        run_id = self._running()
        self.assertEqual(self.ops.recover_interrupted([run_id]), [run_id])
        self.assertEqual(self.store.get_run(run_id)["status"], "failed")
        self.assertEqual(self.ops.snapshot()["counts"]["failed"], 1)

    def test_recovery_batch_is_atomic(self):
        run_id = self._running()
        with self.assertRaises(RunRecoveryError):
            self.ops.recover_interrupted([run_id, "not-a-real-run"])
        self.assertEqual(self.store.get_run(run_id)["status"], "running")

    def test_team_engine_exposes_host_operations_for_its_store(self):
        engine = TeamEngine(self.store, lambda role: None)
        self.assertEqual(engine.operations.snapshot()["total"], 0)
        run_id = self._running()
        self.assertEqual(engine.operations.list_runs("running")[0]["run_id"], run_id)

    def test_no_automatic_recovery_is_reported_or_performed(self):
        run_id = self._running()
        snapshot = self.ops.snapshot(stale_after_seconds=1)
        self.assertFalse(snapshot["recovery_is_automatic"])
        self.assertEqual(self.store.get_run(run_id)["status"], "running")


if __name__ == "__main__":
    unittest.main()
