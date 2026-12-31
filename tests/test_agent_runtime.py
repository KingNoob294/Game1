import tempfile
import unittest
from pathlib import Path

from nick.agent_runtime import (
    AgentRunner, AgentRuntimeStore, CapabilityDenied, InvalidRunState,
    ToolBrokerUnavailable,
)
from nick.tool_broker import ToolBroker


class AgentRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = AgentRuntimeStore(Path(self.tmp.name) / "runtime.sqlite3")
        self.runner = AgentRunner(self.store)

    def tearDown(self):
        self.tmp.cleanup()

    def test_memory_is_isolated_by_agent(self):
        self.store.remember("RESEARCH", "topic", "sources")
        self.store.remember("QA", "topic", "test-cases")
        self.assertEqual(self.store.recall("RESEARCH", "topic"), "sources")
        self.assertEqual(self.store.recall("QA", "topic"), "test-cases")
        self.assertIsNone(self.store.recall("ARCHITECT", "topic"))

    def test_context_memory_is_namespaced(self):
        def handler(ctx, task):
            ctx.remember("last_task", task)
            return ctx.recall("last_task")
        _, output = self.runner.run("RESEARCH", "find evidence", handler)
        self.assertEqual(output, "find evidence")
        self.assertIsNone(self.store.recall("QA", "last_task"))

    def test_denied_capability_prevents_handler_side_effect(self):
        called = []
        def handler(ctx, task):
            ctx.require("workspace.write")
            called.append(True)
            return "should not happen"
        with self.assertRaises(CapabilityDenied):
            self.runner.run("RESEARCH", "restricted", handler)
        self.assertEqual(called, [])
        run = self.store.get_run(self._latest_run_id())
        self.assertEqual(run["status"], "failed")

    def test_allowed_capability_runs_and_completes(self):
        def handler(ctx, task):
            ctx.require("search.github")
            return "evidence collected"
        run_id, output = self.runner.run("RESEARCH", "inspect repository", handler)
        self.assertEqual(output, "evidence collected")
        run = self.store.get_run(run_id)
        self.assertEqual(run["status"], "completed")
        self.assertEqual(run["output"], output)
        self.assertIsNotNone(run["started_at"])
        self.assertIsNotNone(run["finished_at"])

    def test_context_calls_only_injected_broker(self):
        broker = ToolBroker({"search.web": lambda query: "found:" + query})
        def handler(ctx, task):
            return ctx.call_tool("search.web", query=task)
        _, output = self.runner.run(
            "RESEARCH", "global research", handler, tool_broker=broker
        )
        self.assertEqual(output, "found:global research")
        self.assertEqual(broker.audit_events[-1].status, "completed")

    def test_context_without_broker_fails_closed(self):
        with self.assertRaises(ToolBrokerUnavailable):
            self.runner.run(
                "RESEARCH", "task",
                lambda ctx, task: ctx.call_tool("search.web", query=task)
            )

    def test_unknown_agent_is_rejected_before_run_creation(self):
        with self.assertRaises(KeyError):
            self.runner.run("UNKNOWN", "task", lambda ctx, task: "x")
        with self.store._db() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM agent_runs").fetchone()[0], 0)

    def test_handler_failure_is_recorded_without_error_details(self):
        def handler(ctx, task):
            raise RuntimeError("private diagnostic")
        with self.assertRaisesRegex(RuntimeError, "private diagnostic"):
            self.runner.run("QA", "test", handler)
        with self.store._db() as db:
            row = db.execute(
                "SELECT status,output FROM agent_runs ORDER BY created_at DESC LIMIT 1"
            ).fetchone()
        self.assertEqual(row, ("failed", None))

    def test_invalid_state_transition_is_rejected(self):
        run_id = self.store.create_run("QA", "test")
        with self.assertRaises(InvalidRunState):
            self.store.complete_run(run_id, "not started")
        self.store.start_run(run_id)
        self.store.complete_run(run_id, "done")
        with self.assertRaises(InvalidRunState):
            self.store.fail_run(run_id)

    def _latest_run_id(self):
        with self.store._db() as db:
            return db.execute(
                "SELECT run_id FROM agent_runs ORDER BY rowid DESC LIMIT 1"
            ).fetchone()[0]


if __name__ == "__main__":
    unittest.main()
