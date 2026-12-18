import os, sqlite3
from contextlib import closing
from datetime import datetime, timezone

class Duplicate(Exception): pass
SCHEMA = """
CREATE TABLE IF NOT EXISTS candidates(
  id INTEGER PRIMARY KEY AUTOINCREMENT, source_id TEXT, name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE, screening_score REAL, interview_score REAL,
  status TEXT NOT NULL DEFAULT 'APPLIED', source TEXT NOT NULL, created_at TEXT NOT NULL, token_hash TEXT);
CREATE TABLE IF NOT EXISTS status_history(
  id INTEGER PRIMARY KEY AUTOINCREMENT, candidate_id INTEGER NOT NULL, from_status TEXT,
  to_status TEXT NOT NULL, actor TEXT NOT NULL, note TEXT, ts TEXT NOT NULL);
"""
COLS = "id,source_id,name,email,screening_score,interview_score,status,source,created_at"   # never select token_hash
def _now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def conn():
    c = sqlite3.connect(os.environ.get("CANDIDATE_DB", "candidates.db")); c.row_factory = sqlite3.Row; return c
def init():
    with closing(conn()) as c, c:
        c.executescript(SCHEMA)
        if "token_hash" not in [r[1] for r in c.execute("PRAGMA table_info(candidates)")]:   # migrate older DBs
            c.execute("ALTER TABLE candidates ADD COLUMN token_hash TEXT")
def count():
    with closing(conn()) as c: return c.execute("SELECT COUNT(*) FROM candidates").fetchone()[0]
def insert(name, email, screening_score=None, interview_score=None, status="APPLIED", source="api", source_id=None, token_hash=None):
    with closing(conn()) as c, c:
        try:
            cur = c.execute("INSERT INTO candidates(source_id,name,email,screening_score,interview_score,status,source,created_at,token_hash)"
                            " VALUES(?,?,?,?,?,?,?,?,?)", (source_id, name, email.lower(), screening_score, interview_score, status, source, _now(), token_hash))
        except sqlite3.IntegrityError: raise Duplicate(email)
        cid = cur.lastrowid
        c.execute("INSERT INTO status_history(candidate_id,from_status,to_status,actor,note,ts) VALUES(?,?,?,?,?,?)",
                  (cid, None, status, "system", f"created from {source}", _now()))
        return cid
def get(cid):
    with closing(conn()) as c:
        r = c.execute(f"SELECT {COLS} FROM candidates WHERE id=?", (cid,)).fetchone(); return dict(r) if r else None
def list_(status=None, limit=50, offset=0, q=None):
    where, args = [], []
    if status: where.append("status=?"); args.append(status)
    if q:
        esc = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        where.append("(name LIKE ? ESCAPE '\\' OR email LIKE ? ESCAPE '\\')"); args += [f"%{esc}%"] * 2
    w = ("WHERE " + " AND ".join(where)) if where else ""
    with closing(conn()) as c:
        total = c.execute(f"SELECT COUNT(*) FROM candidates {w}", args).fetchone()[0]
        rows = c.execute(f"SELECT {COLS} FROM candidates {w} ORDER BY id LIMIT ? OFFSET ?", args + [limit, offset]).fetchall()
    return total, [dict(r) for r in rows]
def stats():
    with closing(conn()) as c:
        return {r["status"]: r["n"] for r in c.execute("SELECT status, COUNT(*) AS n FROM candidates GROUP BY status")}
def change_status(cid, to, actor, note, scores):
    with closing(conn()) as c, c:
        old = c.execute("SELECT status FROM candidates WHERE id=?", (cid,)).fetchone()["status"]
        c.execute("UPDATE candidates SET status=?, screening_score=?, interview_score=? WHERE id=?",
                  (to, scores["screening_score"], scores["interview_score"], cid))
        c.execute("INSERT INTO status_history(candidate_id,from_status,to_status,actor,note,ts) VALUES(?,?,?,?,?,?)",
                  (cid, old, to, actor, note, _now()))
def history(cid):
    with closing(conn()) as c:
        return [dict(r) for r in c.execute("SELECT from_status,to_status,actor,note,ts FROM status_history WHERE candidate_id=? ORDER BY id", (cid,))]
def find_by_token_hash(h):
    with closing(conn()) as c:
        r = c.execute("SELECT id FROM candidates WHERE token_hash=?", (h,)).fetchone(); return r["id"] if r else None
