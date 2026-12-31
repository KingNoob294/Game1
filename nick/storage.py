"""SQLite-backed local task history, project memory, decisions, and test runs."""
from pathlib import Path
import sqlite3

class ProjectStore:
    def __init__(self, path=".nick/nick.sqlite3"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, task TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS role_outputs(id INTEGER PRIMARY KEY, task_id INTEGER REFERENCES tasks(id) ON DELETE CASCADE, role TEXT NOT NULL, output TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS memory(key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS decisions(decision_key TEXT PRIMARY KEY, status TEXT NOT NULL, detail TEXT NOT NULL, updated_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY, repository TEXT NOT NULL, path TEXT NOT NULL, url TEXT NOT NULL, content_sha256 TEXT NOT NULL, imported_at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS test_runs(id INTEGER PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL, returncode INTEGER, duration_seconds REAL NOT NULL, stdout TEXT NOT NULL, stderr TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
            """)
    def _db(self):
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA foreign_keys=ON")
        return db
    def start_task(self, task):
        with self._db() as db:
            return db.execute("INSERT INTO tasks(task,status) VALUES(?, 'running')", (task,)).lastrowid
    def finish_task(self, task_id, outputs, status="completed"):
        with self._db() as db:
            db.executemany("INSERT INTO role_outputs(task_id,role,output) VALUES(?,?,?)", [(task_id,r,o) for r,o in outputs])
            db.execute("UPDATE tasks SET status=? WHERE id=?", (status,task_id))
    def recent_tasks(self, limit=20):
        with self._db() as db:
            rows = db.execute("SELECT id,task,status,created_at FROM tasks ORDER BY id DESC LIMIT ?", (max(1,min(limit,100)),)).fetchall()
        return [dict(id=r[0],task=r[1],status=r[2],created_at=r[3]) for r in rows]
    def remember(self, key, value):
        with self._db() as db:
            db.execute("INSERT INTO memory(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=CURRENT_TIMESTAMP", (key,value))
    def memories(self):
        with self._db() as db:
            return db.execute("SELECT key,value FROM memory ORDER BY key").fetchall()
    def record_decision(self, key, status, detail):
        if status not in {"CONFIRMED","OPEN","PROPOSAL","REJECTED"}:
            raise ValueError("Unsupported decision status.")
        with self._db() as db:
            db.execute("INSERT INTO decisions(decision_key,status,detail) VALUES(?,?,?) ON CONFLICT(decision_key) DO UPDATE SET status=excluded.status,detail=excluded.detail,updated_at=CURRENT_TIMESTAMP", (key,status,detail))
    def decisions(self):
        with self._db() as db:
            return db.execute("SELECT decision_key,status,detail FROM decisions ORDER BY decision_key").fetchall()
    def record_source(self, repository, path, url, digest):
        with self._db() as db:
            db.execute("INSERT INTO sources(repository,path,url,content_sha256) VALUES(?,?,?,?)", (repository,path,url,digest))
    def record_test_run(self, name, status, returncode, duration_seconds, stdout="", stderr=""):
        with self._db() as db:
            db.execute("INSERT INTO test_runs(name,status,returncode,duration_seconds,stdout,stderr) VALUES(?,?,?,?,?,?)",
                       (name,status,returncode,duration_seconds,stdout[-12000:],stderr[-12000:]))
    def recent_test_runs(self, limit=20):
        with self._db() as db:
            return db.execute("SELECT name,status,returncode,duration_seconds,created_at FROM test_runs ORDER BY id DESC LIMIT ?",
                              (max(1,min(limit,100)),)).fetchall()
