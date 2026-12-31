import json, tempfile, unittest
from pathlib import Path
from nick.workspace import apply_proposal, WorkspaceError

class WorkspaceTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.proposal=self.root/"proposal.json"
 def tearDown(self): self.tmp.cleanup()
 def write(self,path,content): self.proposal.write_text(json.dumps({"files":[{"path":path,"content":content}]}),encoding="utf-8")
 def test_requires_approval(self):
  self.write("docs/a.md","ok")
  with self.assertRaises(WorkspaceError): apply_proposal(str(self.proposal),str(self.root))
 def test_applies_inside_workspace(self):
  self.write("docs/a.md","approved")
  self.assertEqual(apply_proposal(str(self.proposal),str(self.root),True),["docs/a.md"])
  self.assertEqual((self.root/"docs/a.md").read_text(),"approved")
 def test_rejects_parent_traversal(self):
  self.write("../outside.txt","no")
  with self.assertRaises(WorkspaceError): apply_proposal(str(self.proposal),str(self.root),True)
 def test_rejects_absolute_path(self):
  self.write(str(self.root/"outside.txt"),"no")
  with self.assertRaises(WorkspaceError): apply_proposal(str(self.proposal),str(self.root),True)

if __name__=="__main__": unittest.main()
