import unittest

from nick.agents import AGENT_ORDER, get_agent_profile
from nick.orchestrator import Orchestrator, ROLES


class MemoryStore:
    def __init__(self):
        self.finished = None

    def start_task(self, task):
        self.task = task
        return "task-1"

    def record_source(self, *args):
        raise AssertionError("No sources expected in this test")

    def memories(self):
        return []

    def decisions(self):
        return []

    def finish_task(self, task_id, outputs, status="completed"):
        self.finished = (task_id, outputs, status)


class RecordingProvider:
    def __init__(self):
        self.prompts = []

    def generate(self, prompt):
        self.prompts.append(prompt)
        return f"output-{len(self.prompts)}"


class LegacyOrchestratorAlignmentTests(unittest.TestCase):
    def test_role_registry_matches_all_eight_canonical_agents(self):
        self.assertEqual(tuple(role.name for role in ROLES), AGENT_ORDER)
        self.assertEqual(len(ROLES), 8)
        for role in ROLES:
            self.assertEqual(role.mission, get_agent_profile(role.name).mission)

    def test_orchestrator_executes_all_eight_roles_in_canonical_order(self):
        provider = RecordingProvider()
        store = MemoryStore()
        engine = Orchestrator(
            provider, github=None, repositories=(), max_files=0,
            max_chars=0, max_total_chars=0, store=store,
        )

        outputs = engine.run("audit agent pipeline")

        self.assertEqual(tuple(name for name, _ in outputs), AGENT_ORDER)
        self.assertEqual(len(provider.prompts), 8)
        self.assertEqual(store.finished, ("task-1", outputs, "completed"))
        for index, role in enumerate(AGENT_ORDER, start=1):
            self.assertIn(f"You are NICK role {role}.", provider.prompts[index - 1])
            self.assertEqual(outputs[index - 1][1], f"output-{index}")

    def test_failure_marks_task_failed(self):
        class FailingProvider:
            def generate(self, prompt):
                raise RuntimeError("provider unavailable")

        store = MemoryStore()
        engine = Orchestrator(
            FailingProvider(), github=None, repositories=(), max_files=0,
            max_chars=0, max_total_chars=0, store=store,
        )
        with self.assertRaisesRegex(RuntimeError, "provider unavailable"):
            engine.run("failure path")
        self.assertEqual(store.finished, ("task-1", [], "failed"))


if __name__ == "__main__":
    unittest.main()
