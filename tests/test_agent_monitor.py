import tempfile
import unittest
from pathlib import Path

from nick.agent_monitor import AgentMonitor
from nick.agent_runtime import AgentRuntimeStore


class AgentMonitorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "monitor.sqlite3"
        self.store = AgentRuntimeStore(self.db_path)
        self.monitor = AgentMonitor(self.db_path)

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, agent_id, status):
        run_id = self.store.create_run(agent_id, "sensitive task text")
        if status in {"running", "completed", "failed"}:
            self.store.start_run(run_id)
        if status == "completed":
            self.store.complete_run(run_id, "sensitive output")
        elif status == "failed":
            self.store.fail_run(run_id)
        return run_id

    def test_snapshot_counts_all_lifecycle_states(self):
        self._run("CORE", "queued")
        self._run("QA", "running")
        self._run("SECURITY", "completed")
        self._run("DEVELOPER", "failed")

        snapshot = self.monitor.snapshot()
        self.assertEqual(snapshot["counts"], {
            "queued": 1, "running": 1, "completed": 1, "failed": 1
        })
        self.assertEqual(snapshot["total"], 4)
        self.assertFalse(snapshot["recovery_is_automatic"])

    def test_reports_only_old_running_candidates_without_task_or_output(self):
        old_id = self._run("QA", "running")
        self._run("CORE", "completed")
        with self.store._db() as db:
            db.execute(
                "UPDATE agent_runs SET started_at=datetime('now','-1 hour') WHERE run_id=?",
                (old_id,),
            )

        snapshot = self.monitor.snapshot(stale_after_seconds=60)
        self.assertEqual(snapshot["stale_candidate_count"], 1)
        candidate = snapshot["stale_candidates"][0]
        self.assertEqual(candidate["run_id"], old_id)
        self.assertEqual(candidate["agent_id"], "QA")
        self.assertGreaterEqual(candidate["age_seconds"], 3600)
        self.assertNotIn("task", candidate)
        self.assertNotIn("output", candidate)

    def test_recent_running_entry_is_not_stale(self):
        self._run("QA", "running")
        snapshot = self.monitor.snapshot(stale_after_seconds=3600)
        self.assertEqual(snapshot["stale_candidates"], [])

    def test_stale_candidate_limit_is_bounded(self):
        ids = [self._run("QA", "running") for _ in range(3)]
        with self.store._db() as db:
            db.execute(
                "UPDATE agent_runs SET started_at=datetime('now','-1 hour') "
                "WHERE run_id IN (?,?,?)", ids
            )
        snapshot = self.monitor.snapshot(stale_after_seconds=60, limit=2)
        self.assertEqual(snapshot["stale_candidate_count"], 2)

    def test_invalid_limits_are_rejected(self):
        with self.assertRaises(ValueError):
            self.monitor.snapshot(stale_after_seconds=0)
        with self.assertRaises(ValueError):
            self.monitor.snapshot(limit=0)
        with self.assertRaises(ValueError):
            self.monitor.snapshot(stale_after_seconds=True)


if __name__ == "__main__":
    unittest.main()
