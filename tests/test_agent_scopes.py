import unittest

from nick.agent_scopes import AgentScopedToolBroker, DEFAULT_AGENT_WRITE_SCOPES
from nick.agents import get_agent_profile
from nick.agent_runtime import CapabilityDenied
from nick.tool_broker import ToolAuditEvent


class FakeBroker:
    def __init__(self, validation=None):
        self.calls = []
        self.validation = validation or {
            "available": True, "passed": True, "findings": [],
            "changed_paths": [], "scope_checked": False,
            "scope_status": "not_configured",
        }
        self.audit_events = ()

    def invoke(self, profile, capability, **arguments):
        self.calls.append((profile.agent_id, capability, arguments))
        if capability == "workspace.validate":
            return dict(self.validation)
        return {"created": True, "path": arguments.get("path")}


class AgentScopeTests(unittest.TestCase):
    def test_default_scopes_match_role_policy(self):
        self.assertEqual(DEFAULT_AGENT_WRITE_SCOPES["CORE"], ())
        self.assertEqual(DEFAULT_AGENT_WRITE_SCOPES["RESEARCH"], ())
        self.assertEqual(DEFAULT_AGENT_WRITE_SCOPES["ARCHITECT"], ("docs/",))
        self.assertIn("nick/", DEFAULT_AGENT_WRITE_SCOPES["DEVELOPER"])
        self.assertIn("game/", DEFAULT_AGENT_WRITE_SCOPES["GAME_ANDROID"])
        self.assertEqual(DEFAULT_AGENT_WRITE_SCOPES["QA"], ())
        self.assertEqual(DEFAULT_AGENT_WRITE_SCOPES["SECURITY"], ())

    def test_architect_can_write_docs_but_not_game_code(self):
        base = FakeBroker()
        broker = AgentScopedToolBroker(base)
        architect = get_agent_profile("ARCHITECT")
        self.assertTrue(architect.writes_workspace)
        self.assertTrue(broker.invoke(
            architect, "workspace.write", path="docs/ADR.md",
            content="# ADR", create=True,
        )["created"])
        with self.assertRaises(CapabilityDenied):
            broker.invoke(
                architect, "workspace.write", path="game/core/new.gd",
                content="extends RefCounted", create=True,
            )
        self.assertEqual(broker.audit_events[-1].status, "denied")
        self.assertEqual(len(base.calls), 1)

    def test_developer_and_game_android_have_distinct_scopes(self):
        base = FakeBroker()
        broker = AgentScopedToolBroker(base)
        developer = get_agent_profile("DEVELOPER")
        android = get_agent_profile("GAME_ANDROID")
        broker.invoke(developer, "workspace.write", path="nick/new.py",
                      content="x=1", create=True)
        with self.assertRaises(CapabilityDenied):
            broker.invoke(developer, "workspace.write", path="game/core/new.gd",
                          content="x", create=True)
        broker.invoke(android, "workspace.write", path="game/core/new.gd",
                      content="extends RefCounted", create=True)
        with self.assertRaises(CapabilityDenied):
            broker.invoke(android, "workspace.write", path="nick/new.py",
                          content="x=1", create=True)

    def test_read_only_roles_cannot_write(self):
        for role in ("CORE", "RESEARCH", "QA", "SECURITY"):
            with self.subTest(role=role):
                base = FakeBroker()
                broker = AgentScopedToolBroker(base)
                with self.assertRaises(CapabilityDenied):
                    broker.invoke(
                        get_agent_profile(role), "workspace.write",
                        path="docs/notes.md", content="x", create=True,
                    )
                self.assertEqual(base.calls, [])

    def test_model_cannot_escape_scope_with_absolute_or_parent_path(self):
        broker = AgentScopedToolBroker(FakeBroker())
        profile = get_agent_profile("ARCHITECT")
        for path in ("/tmp/escape.py", "../outside.py", "docs/../../outside.py"):
            with self.subTest(path=path):
                with self.assertRaises(CapabilityDenied):
                    broker.invoke(profile, "workspace.write", path=path,
                                  content="x", create=True)

    def test_validation_applies_agent_scope_to_changed_paths(self):
        base = FakeBroker({
            "available": True, "passed": True, "findings": [],
            "changed_paths": [
                {"status": " M", "path": "docs/ADR.md"},
                {"status": " M", "path": "game/core/world_state.gd"},
            ],
            "scope_checked": False, "scope_status": "not_configured",
        })
        broker = AgentScopedToolBroker(base)
        result = broker.invoke(get_agent_profile("ARCHITECT"), "workspace.validate")
        self.assertFalse(result["passed"])
        self.assertTrue(result["scope_checked"])
        self.assertEqual(result["scope_status"], "checked")
        self.assertTrue(any("out-of-scope" in item for item in result["findings"]))

    def test_validation_reports_clean_when_all_changes_are_in_scope(self):
        base = FakeBroker({
            "available": True, "passed": True, "findings": [],
            "changed_paths": [{"status": " M", "path": "docs/ADR.md"}],
        })
        result = AgentScopedToolBroker(base).invoke(
            get_agent_profile("ARCHITECT"), "workspace.validate"
        )
        self.assertTrue(result["passed"])
        self.assertTrue(result["scope_checked"])


if __name__ == "__main__":
    unittest.main()
