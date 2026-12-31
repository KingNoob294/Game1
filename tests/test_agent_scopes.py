import unittest

from nick.agent_scopes import AgentScopedToolBroker, DEFAULT_AGENT_WRITE_SCOPES
from nick.agents import get_agent_profile
from nick.agent_runtime import CapabilityDenied


class FakeBroker:
    def __init__(self):
        self.calls = []
        self.audit_events = ()

    def invoke(self, profile, capability, **arguments):
        self.calls.append((profile.agent_id, capability, arguments))
        if capability == "workspace.list":
            return [
                {"name": "docs", "kind": "directory"},
                {"name": "scenes", "kind": "directory"},
                {"name": "game", "kind": "directory"},
                {"name": "nick", "kind": "directory"},
                {"name": "tests", "kind": "directory"},
                {"name": ".git", "kind": "directory"},
            ]
        return {"passed": True, "scope_status": "not_configured"}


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
        )["passed"])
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
        for path in ("/tmp/escape.py", "../outside.py", "docs/../../outside.py", "docs\\..\\outside.py"):
            with self.subTest(path=path):
                with self.assertRaises(CapabilityDenied):
                    broker.invoke(profile, "workspace.write", path=path,
                                  content="x", create=True)

    def test_read_scopes_allow_only_role_relevant_files(self):
        broker = AgentScopedToolBroker(FakeBroker())
        architect = get_agent_profile("ARCHITECT")
        broker.invoke(architect, "workspace.read", path="docs/ADR.md")
        broker.invoke(architect, "workspace.read", path="game/core/world_state.gd")
        with self.assertRaises(CapabilityDenied):
            broker.invoke(architect, "workspace.read", path="unknown/private.py")
        with self.assertRaises(CapabilityDenied):
            broker.invoke(architect, "workspace.read", path=".env.local")

    def test_root_listing_is_filtered_to_role_scope(self):
        base = FakeBroker()
        broker = AgentScopedToolBroker(base)
        result = broker.invoke(get_agent_profile("GAME_ART"), "workspace.list")
        self.assertEqual([item["name"] for item in result], ["docs", "scenes"])
        self.assertNotIn(".git", [item["name"] for item in result])

    def test_read_only_researcher_can_read_but_cannot_write(self):
        base = FakeBroker()
        broker = AgentScopedToolBroker(base)
        researcher = get_agent_profile("RESEARCH")
        broker.invoke(researcher, "workspace.read", path="nick/team_engine.py")
        with self.assertRaises(CapabilityDenied):
            broker.invoke(researcher, "workspace.write", path="docs/report.md",
                          content="x", create=True)

    def test_global_validation_is_delegated_without_agent_scope_false_positive(self):
        base = FakeBroker()
        result = AgentScopedToolBroker(base).invoke(
            get_agent_profile("QA"), "workspace.validate"
        )
        self.assertTrue(result["passed"])
        self.assertEqual(base.calls[0][1], "workspace.validate")


if __name__ == "__main__":
    unittest.main()
