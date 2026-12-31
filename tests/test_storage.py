import tempfile, unittest
from pathlib import Path
from nick.storage import ProjectStore

class StorageTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.store=ProjectStore(Path(self.tmp.name)/"state.sqlite3")
 def tearDown(self): self.tmp.cleanup()
 def test_task_history(self):
  task=self.store.start_task("test"); self.store.finish_task(task,[("QA","pass")])
  self.assertEqual(self.store.recent_tasks()[0]["status"],"completed")
 def test_memory_upsert(self):
  self.store.remember("engine","Godot"); self.store.remember("engine","Godot 4")
  self.assertEqual(self.store.memories(),[("engine","Godot 4")])
 def test_decision_validation(self):
  with self.assertRaises(ValueError): self.store.record_decision("x","MAYBE","bad")
  self.store.record_decision("x","OPEN","needs confirmation")
  self.assertEqual(self.store.decisions()[0][1],"OPEN")
 def test_source_provenance(self):
  self.store.record_source("a/b","README.md","https://example.test","abc")
  with self.store._db() as db: self.assertEqual(db.execute("SELECT COUNT(*) FROM sources").fetchone()[0],1)

if __name__=="__main__": unittest.main()
