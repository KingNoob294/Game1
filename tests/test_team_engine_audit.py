import tempfile
import unittest
from pathlib import Path

from nick.agent_runtime import (
    AgentRuntimeStore, CapabilityDenied, PersistentAuditBroker,
)
from nick.agents import get_agent_profile
from nick.team_engine import TeamEngine
from nick.tool_broker import ToolBroker


class TeamEngineAuditIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = AgentRuntimeStore(Path(self.temp_dir.name) / "runtime.sqlite3")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_team_engine_wraps_broker_with_persistent_audit(self):
        broker = ToolBroker({"search.web": lambda query: {"result": query}})
        engine = TeamEngine(self.store, lambda role: object(), tool_broker=broker)
        self.assertIsInstance(engine.tool_broker, PersistentAuditBroker)

        result = engine.tool_broker.invoke(
            get_agent_profile("RESEARCH"), "search.web", query="private search term"
        )
        self.assertEqual(result, {"result": "private search term"})

        events = self.store.tool_audit_events(agent_id="RESEARCH")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["capability"], "search.web")
        self.assertEqual(events[0]["status"], "completed")
        self.assertNotIn("private search term", str(events[0]))

    def test_denied_tool_attempt_is_persisted(self):
        broker = ToolBroker({"workspace.write": lambda **kwargs: "written"})
        engine = TeamEngine(self.store, lambda role: object(), tool_broker=broker)

        with self.assertRaises(CapabilityDenied):
            engine.tool_broker.invoke(
                get_agent_profile("RESEARCH"), "workspace.write", path="secret.py"
            )

        events = self.store.tool_audit_events(agent_id="RESEARCH")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["status"], "denied")
        self.assertNotIn("secret.py", str(events[0]))

    def test_failed_tool_call_is_persisted_without_exception_details(self):
        def fail(**kwargs):
            raise RuntimeError("sensitive exception detail")

        broker = ToolBroker({"tests.run": fail})
        engine = TeamEngine(self.store, lambda role: object(), tool_broker=broker)

        with self.assertRaisesRegex(RuntimeError, "sensitive exception detail"):
            engine.tool_broker.invoke(get_agent_profile("QA"), "tests.run")

        events = self.store.tool_audit_events(agent_id="QA")
        self.assertEqual(events[0]["status"], "failed")
        self.assertNotIn("sensitive exception detail", str(events[0]))


if __name__ == "__main__":
    unittest.main()
