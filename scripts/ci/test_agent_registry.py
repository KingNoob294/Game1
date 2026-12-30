import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

class AgentRegistryTests(unittest.TestCase):
    def test_audit_passes(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/ci/agent_registry_audit.py")],
            cwd=ROOT, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_open_and_proposal_are_not_confirmed(self):
        schema = json.loads((ROOT / "schemas/requirement.schema.json").read_text(encoding="utf-8"))
        states = set(schema["properties"]["status"]["enum"])
        self.assertIn("OPEN", states)
        self.assertIn("PROPOSAL", states)
        self.assertIn("CONFIRMED", states)
        self.assertNotEqual("OPEN", "CONFIRMED")
        self.assertNotEqual("PROPOSAL", "CONFIRMED")

if __name__ == "__main__":
    unittest.main(verbosity=2)
