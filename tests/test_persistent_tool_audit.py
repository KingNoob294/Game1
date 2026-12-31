import tempfile
import unittest
from pathlib import Path
from nick.agent_runtime import AgentRuntimeStore, PersistentAuditBroker
from nick.agents import get_agent_profile
from nick.tool_broker import ToolBroker

class AuditTests(unittest.TestCase):
    def test_success_persists_metadata_without_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AgentRuntimeStore(Path(tmp) / 'audit.sqlite3')
            broker = PersistentAuditBroker(ToolBroker({'workspace.read': lambda path, **kwargs: {'content': 'PRIVATE'}}), store)
            broker.invoke(get_agent_profile('CORE'), 'workspace.read', path='README.md')
            event = store.tool_audit_events()[0]
            self.assertEqual(event['status'], 'completed')
            self.assertNotIn('PRIVATE', repr(event))

    def test_denial_is_persisted(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = AgentRuntimeStore(Path(tmp) / 'audit.sqlite3')
            broker = PersistentAuditBroker(ToolBroker({}), store)
            with self.assertRaises(Exception):
                broker.invoke(get_agent_profile('RESEARCH'), 'workspace.write', path='x', content='secret')
            self.assertEqual(store.tool_audit_events()[0]['status'], 'denied')

if __name__ == '__main__':
    unittest.main()
