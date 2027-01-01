"""End-to-end TeamEngine integration across all eight registered roles."""
import tempfile
import unittest
from pathlib import Path

from nick.agents import AGENT_ORDER
from nick.agent_runtime import AgentRuntimeStore
from nick.team_engine import TeamEngine
from nick.tool_broker import ToolBroker


class ToolCallingProvider:
    """Deterministic model double that exercises the real model-tool dispatch."""

    def __init__(self, calls):
        self.calls = calls

    def generate_with_tools(self, prompt, declarations, execute_tool, *,
                            max_rounds, max_tool_calls):
        self.assertions = {
            "rounds": max_rounds,
            "tool_calls": max_tool_calls,
            "declarations": {item["name"] for item in declarations},
        }
        self.calls.append(self.assertions)
        if "workspace_list" not in self.assertions["declarations"]:
            raise AssertionError("role was not given its expected read-only tool")
        result = execute_tool("workspace_list", {"path": "."})
        if not isinstance(result, list):
            raise AssertionError("tool result was not returned to the model")
        return "integrated-report"


class TeamEngineEndToEndTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = AgentRuntimeStore(Path(self.tmp.name) / "runtime.sqlite3")
        self.model_calls = []
        self.tool_calls = []
        broker = ToolBroker({
            "workspace.list": lambda path=".": self.tool_calls.append(path)
            or [{"name": "README.md"}]
        })
        self.engine = TeamEngine(
            self.store,
            lambda role: ToolCallingProvider(self.model_calls),
            tool_broker=broker,
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_all_eight_roles_complete_real_engine_tool_memory_and_audit_path(self):
        result = self.engine.run("exercise all specialist runtimes", evidence="test fixture")

        self.assertEqual(tuple(item.agent_id for item in result.results), AGENT_ORDER)
        self.assertEqual(len(self.model_calls), 8)
        self.assertEqual(self.tool_calls, ["."] * 8)

        for item in result.results:
            self.assertEqual(item.output, "integrated-report")
            persisted = self.store.get_run(item.run_id)
            self.assertIsNotNone(persisted)
            self.assertEqual(persisted["agent_id"], item.agent_id)
            self.assertEqual(persisted["status"], "completed")
            self.assertEqual(persisted["output"], "integrated-report")
            self.assertEqual(
                self.store.recall(item.agent_id, "last_task"),
                "exercise all specialist runtimes",
            )
            self.assertEqual(
                self.store.recall(item.agent_id, "last_report"),
                "integrated-report",
            )

        audit = self.store.tool_audit_events(limit=100)
        completed = [
            event for event in audit
            if event["capability"] == "workspace.list"
            and event["status"] == "completed"
        ]
        self.assertEqual(len(completed), 8)
        self.assertEqual({event["agent_id"] for event in completed}, set(AGENT_ORDER))

    def test_model_tool_round_and_call_limits_are_enforced_by_engine_contract(self):
        self.engine.run("verify tool-call bounds")
        self.assertTrue(all(call["rounds"] == 4 for call in self.model_calls))
        self.assertTrue(all(call["tool_calls"] == 8 for call in self.model_calls))

    def test_empty_model_report_persists_failed_run_and_does_not_store_report(self):
        class EmptyProvider:
            def generate(self, prompt):
                return " "

        engine = TeamEngine(self.store, lambda role: EmptyProvider())
        with self.assertRaises(ValueError):
            engine.run("force invalid model output")

        with self.store._db() as db:
            row = db.execute(
                "SELECT agent_id, status FROM agent_runs ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
        self.assertEqual(row, ("CORE", "failed"))
        self.assertIsNone(self.store.recall("CORE", "last_report"))


if __name__ == "__main__":
    unittest.main()
