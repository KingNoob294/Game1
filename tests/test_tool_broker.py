import unittest

from nick.agents import AgentProfile, get_agent_profile
from nick.agent_runtime import CapabilityDenied
from nick.tool_broker import ToolBroker, ToolNotRegistered


class ToolBrokerTests(unittest.TestCase):
    def test_authorized_role_can_call_host_registered_tool(self):
        broker = ToolBroker({"search.web": lambda query: "result:" + query})
        result = broker.invoke(get_agent_profile("RESEARCH"), "search.web", query="Godot")
        self.assertEqual(result, "result:Godot")
        self.assertEqual(broker.audit_events[-1].status, "completed")

    def test_unauthorized_role_is_denied_before_handler(self):
        called = []
        broker = ToolBroker({"workspace.write": lambda **kw: called.append(kw)})
        with self.assertRaises(CapabilityDenied):
            broker.invoke(get_agent_profile("RESEARCH"), "workspace.write", path="x")
        self.assertEqual(called, [])
        self.assertEqual(broker.audit_events[-1].status, "denied")

    def test_forged_profile_cannot_escalate_capabilities(self):
        called = []
        canonical = get_agent_profile("RESEARCH")
        forged = AgentProfile(
            agent_id=canonical.agent_id,
            display_name=canonical.display_name,
            mission=canonical.mission,
            capabilities=canonical.capabilities + ("workspace.write",),
            restrictions=canonical.restrictions,
            memory_scope=canonical.memory_scope,
            writes_workspace=True,
        )
        broker = ToolBroker({"workspace.write": lambda **kw: called.append(kw)})
        with self.assertRaises(CapabilityDenied):
            broker.invoke(forged, "workspace.write", path="important.py")
        self.assertEqual(called, [])
        self.assertEqual(broker.audit_events[-1].status, "denied")

    def test_unknown_profile_id_is_denied(self):
        forged = AgentProfile(
            agent_id="ROOT",
            display_name="Root",
            mission="",
            capabilities=("workspace.write",),
            restrictions=(),
        )
        broker = ToolBroker({"workspace.write": lambda **kw: "written"})
        with self.assertRaises(CapabilityDenied):
            broker.invoke(forged, "workspace.write", path="x")
        self.assertEqual(broker.audit_events[-1].status, "denied")

    def test_unregistered_capability_fails_closed(self):
        broker = ToolBroker()
        with self.assertRaises(ToolNotRegistered):
            broker.invoke(get_agent_profile("QA"), "tests.run", target="unit")
        self.assertEqual(broker.audit_events[-1].status, "unavailable")

    def test_handler_failure_is_audited_and_propagated(self):
        def fail(**kwargs):
            raise RuntimeError("tool failure")
        broker = ToolBroker({"tests.run": fail})
        with self.assertRaisesRegex(RuntimeError, "tool failure"):
            broker.invoke(get_agent_profile("QA"), "tests.run")
        self.assertEqual(broker.audit_events[-1].status, "failed")

    def test_duplicate_registration_rejected(self):
        broker = ToolBroker({"search.web": lambda: None})
        with self.assertRaises(ValueError):
            broker.register("search.web", lambda: None)


if __name__ == "__main__":
    unittest.main()
