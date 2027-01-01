import os
import tempfile
import unittest
from pathlib import Path

from nick.agents import AGENT_ORDER, get_agent_profile
from nick.agent_runtime import AgentRuntimeStore
from nick.process_tool_bridge import ParentToolProcessRunner
from nick.team_engine import TeamEngine


class Provider:
    def __init__(self, role, calls):
        self.role, self.calls = role, calls

    def generate(self, prompt):
        self.calls.append((self.role, os.getpid()))
        return "report-" + self.role


class TeamEngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = AgentRuntimeStore(Path(self.tmp.name) / "team.sqlite3")
        self.calls = []
        self.engine = TeamEngine(self.store, lambda role: Provider(role, self.calls))

    def tearDown(self):
        self.tmp.cleanup()

    def test_eight_roles_execute_in_registry_order(self):
        result = self.engine.run("inspect project", evidence="fixture")
        self.assertEqual(tuple(x.agent_id for x in result.results), AGENT_ORDER)
        self.assertEqual([x[0] for x in self.calls], list(AGENT_ORDER))
        self.assertEqual(len({x.run_id for x in result.results}), 8)

    def test_private_memory_is_persisted_per_role(self):
        self.engine.run("first")
        self.engine.run("second")
        for role in AGENT_ORDER:
            self.assertEqual(self.store.recall(role, "last_task"), "second")
            self.assertEqual(self.store.recall(role, "last_report"), "report-" + role)

    def test_all_profiles_allow_model_generation(self):
        for role in AGENT_ORDER:
            self.assertIn("model.generate", get_agent_profile(role).capabilities)

    def test_model_tool_calls_are_routed_through_role_scoped_broker(self):
        from nick.tool_broker import ToolBroker

        invoked = []
        broker = ToolBroker({
            "workspace.list": lambda path=".": invoked.append(path) or [{"name": "README.md"}]
        })
        observed = []

        class ToolProvider:
            def generate(self, prompt):
                return "report"

            def generate_with_tools(self, prompt, declarations, execute_tool,
                                    *, max_rounds, max_tool_calls):
                names = {item["name"] for item in declarations}
                observed.append(names)
                execute_tool("workspace_list", {"path": "."})
                return "tool-report"

        engine = TeamEngine(self.store, lambda role: ToolProvider(), tool_broker=broker)
        result = engine.run("inspect local workspace")
        self.assertEqual(len(result.results), len(AGENT_ORDER))
        self.assertEqual(invoked, ["."] * len(AGENT_ORDER))
        self.assertIn("run_python_tests", observed[AGENT_ORDER.index("QA")])
        self.assertIn("workspace_diff", observed[AGENT_ORDER.index("SECURITY")])
        self.assertNotIn("run_python_tests", observed[AGENT_ORDER.index("RESEARCH")])
        self.assertTrue(all(item.output == "tool-report" for item in result.results))

    def test_process_backed_engine_keeps_provider_and_memory_in_parent(self):
        calls = []
        engine = TeamEngine(
            self.store,
            lambda role: Provider(role, calls),
            process_runner=ParentToolProcessRunner(),
        )
        result = engine.run("process-backed run")
        self.assertEqual(tuple(item.agent_id for item in result.results), AGENT_ORDER)
        self.assertEqual([role for role, _ in calls], list(AGENT_ORDER))
        self.assertTrue(all(pid == os.getpid() for _, pid in calls))
        for role in AGENT_ORDER:
            self.assertEqual(self.store.recall(role, "last_report"), "report-" + role)

    def test_empty_task_rejected(self):
        with self.assertRaises(ValueError):
            self.engine.run(" ")
        self.assertEqual(self.calls, [])

    def test_empty_provider_output_marks_run_failed(self):
        class Empty:
            def generate(self, prompt):
                return " "

        engine = TeamEngine(self.store, lambda role: Empty())
        with self.assertRaises(ValueError):
            engine.run("task")
        with self.store._db() as db:
            row = db.execute(
                "SELECT agent_id,status FROM agent_runs ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
        self.assertEqual(row, ("CORE", "failed"))


if __name__ == "__main__":
    unittest.main()
