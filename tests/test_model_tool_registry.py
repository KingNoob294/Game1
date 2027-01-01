import unittest
from unittest.mock import patch

from nick.agents import AGENT_PROFILES, AgentProfile
from nick.model_tools import (
    _DECLARATIONS,
    _TOOL_CAPABILITIES,
    tool_declarations_for_profile,
    validate_tool_registry,
)


class ModelToolRegistryTests(unittest.TestCase):
    def test_registry_is_internally_consistent(self):
        validate_tool_registry()

    def test_every_registered_role_receives_only_granted_tools(self):
        for agent_id, profile in AGENT_PROFILES.items():
            with self.subTest(agent_id=agent_id):
                declarations = tool_declarations_for_profile(profile)
                for declaration in declarations:
                    capability = _TOOL_CAPABILITIES[declaration["name"]]
                    self.assertIn(capability, profile.capabilities)

    def test_all_declarations_have_exactly_one_dispatch_mapping(self):
        self.assertEqual(set(_DECLARATIONS), set(_TOOL_CAPABILITIES))
        for name, declaration in _DECLARATIONS.items():
            self.assertEqual(declaration["name"], name)

    def test_forged_profile_cannot_obtain_model_tool_declarations(self):
        canonical = AGENT_PROFILES["RESEARCH"]
        forged = AgentProfile(
            agent_id=canonical.agent_id,
            display_name=canonical.display_name,
            mission=canonical.mission,
            capabilities=canonical.capabilities + ("workspace.write",),
            restrictions=canonical.restrictions,
            memory_scope=canonical.memory_scope,
            writes_workspace=True,
        )
        with self.assertRaises(ValueError):
            tool_declarations_for_profile(forged)

    def test_unknown_profile_cannot_obtain_model_tool_declarations(self):
        forged = AgentProfile("ROOT", "Root", "root", ("workspace.write",), ())
        with self.assertRaises(ValueError):
            tool_declarations_for_profile(forged)

    def test_registry_fails_closed_when_mapping_has_no_declaration(self):
        with patch.dict(_TOOL_CAPABILITIES, {"unmapped": "workspace.read"}):
            with self.assertRaises(ValueError):
                validate_tool_registry()

    def test_registry_fails_closed_when_capability_has_no_role_grant(self):
        with patch.dict(_TOOL_CAPABILITIES, {"workspace_read": "root.admin"}):
            with self.assertRaises(ValueError):
                validate_tool_registry()


if __name__ == "__main__":
    unittest.main()
