import unittest

from nick.agents import AGENT_ORDER, AGENT_PROFILES, get_agent_profile, validate_agent_registry


class AgentRegistryTests(unittest.TestCase):
    def test_registry_contains_eight_unique_roles(self):
        validate_agent_registry()
        self.assertEqual(len(AGENT_PROFILES), 8)
        self.assertEqual(len(set(AGENT_ORDER)), 8)

    def test_new_specialist_roles_exist(self):
        self.assertEqual(get_agent_profile("GAME_ANDROID").agent_id, "GAME_ANDROID")
        self.assertEqual(get_agent_profile("GAME_ART").agent_id, "GAME_ART")

    def test_all_profiles_have_missions_and_boundaries(self):
        for profile in AGENT_PROFILES.values():
            self.assertTrue(profile.mission.strip())
            self.assertTrue(profile.capabilities)
            self.assertTrue(profile.restrictions)

    def test_unknown_role_is_rejected(self):
        with self.assertRaises(KeyError):
            get_agent_profile("UNKNOWN")

    def test_profiles_do_not_claim_to_be_independent_runtimes(self):
        # Registry entries are declarative metadata, not live model workers.
        self.assertTrue(all(profile.memory_scope == "task" for profile in AGENT_PROFILES.values()))


if __name__ == "__main__":
    unittest.main()
