"""Explicitly approved, path-confined workspace proposal application."""
import json, os, tempfile
from pathlib import Path

class WorkspaceError(RuntimeError): pass

def apply_proposal(proposal_path, workspace, approved=False):
    if not approved: raise WorkspaceError("Refusing to apply without explicit --approve.")
    root=Path(workspace).resolve()
    proposal=json.loads(Path(proposal_path).read_text(encoding="utf-8"))
    entries=proposal.get("files")
    if not isinstance(entries,list) or not entries: raise WorkspaceError("Proposal requires a non-empty files array.")
    written=[]
    for item in entries:
        if not isinstance(item,dict) or not isinstance(item.get("path"),str) or not isinstance(item.get("content"),str):
            raise WorkspaceError("Each file requires string path and content.")
        rel=Path(item["path"])
        if rel.is_absolute() or ".." in rel.parts: raise WorkspaceError("Absolute paths and parent traversal are forbidden.")
        target=root/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        resolved=target.resolve()
        if resolved!=root and root not in resolved.parents: raise WorkspaceError("Target escapes workspace.")
        if target.is_symlink(): raise WorkspaceError("Symlink targets are forbidden.")
        fd,tmp=tempfile.mkstemp(prefix=".nick-",dir=str(target.parent))
        try:
            with os.fdopen(fd,"w",encoding="utf-8",newline="") as stream:
                stream.write(item["content"]); stream.flush(); os.fsync(stream.fileno())
            os.replace(tmp,target)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
        written.append(str(rel))
    return written
