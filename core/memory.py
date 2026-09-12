"""Long-term memory for Jarvis: the backbone for self-evolution.

SQLite-backed (stdlib `sqlite3`), stored in `data/jarvis_memory.db`.
Four tables:

- `facts`       -- key -> value ("wifi password" -> "..."), with source
                   and confidence.
- `episodes`    -- timestamped events ("uploaded VOD, 2h14m"), the raw
                   material for later pattern detection.
- `preferences` -- learned settings ("always record 1080p").
- `skills`      -- the skill registry: provenance, hashes, permissions,
                   status, test results, rollback history. This table is
                   the trust boundary that lets the agent install skills
                   from GitHub / Hugging Face / the local LLM without
                   asking the human first.

Design notes:

- One short-lived connection per operation (with `check_same_thread` off
  by construction) so the voice loop, the GUI worker, and the web
  dashboard can all use the same MemoryStore concurrently.
- WAL journal mode so concurrent readers never block a writer.
- Semantic (embedding) retrieval is intentionally out of scope for this
  first version; keyword search is the fast path, and a semantic layer
  can sit alongside it later without any schema change.
"""
import datetime
import difflib
import json
import sqlite3
import threading
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS facts (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'user',
    confidence REAL NOT NULL DEFAULT 1.0,
    created_at TEXT,
    last_accessed_at TEXT
);

CREATE TABLE IF NOT EXISTS episodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    category TEXT,
    summary TEXT NOT NULL,
    payload TEXT
);
CREATE INDEX IF NOT EXISTS idx_episodes_ts ON episodes(ts);

CREATE TABLE IF NOT EXISTS preferences (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS skills (
    name TEXT PRIMARY KEY,
    origin TEXT NOT NULL DEFAULT 'user',   -- 'user' | 'generated' | 'github' | 'huggingface'
    source TEXT,                           -- repo URL / model id / 'local llm'
    ref TEXT,                              -- commit SHA / model revision
    sha256 TEXT,                           -- content hash for verification
    permissions TEXT,                      -- JSON list of permission strings
    status TEXT NOT NULL DEFAULT 'pending',-- pending|sandboxed|installed|failed|rolled_back
    tests_passed INTEGER NOT NULL DEFAULT 0,
    tests_total INTEGER NOT NULL DEFAULT 0,
    rollbacks INTEGER NOT NULL DEFAULT 0,
    installed_at TEXT,
    last_error TEXT
);
"""


def _now() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


class MemoryStore:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._write_lock = threading.Lock()

        conn = self._connect()
        try:
            conn.executescript(_SCHEMA)
            conn.commit()
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=10000")
        return conn

    # ------------------------------------------------------------- facts
    def remember_fact(self, key: str, value, source: str = "user", confidence: float = 1.0) -> None:
        """Store (or overwrite) a fact. Keys are normalized to lowercase."""
        key = key.strip().lower()
        if not key:
            raise ValueError("fact key cannot be empty")
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO facts (key, value, source, confidence, created_at, last_accessed_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value = excluded.value,
                        source = excluded.source,
                        confidence = excluded.confidence
                    """,
                    (key, str(value), source, float(confidence), _now(), _now()),
                )
                conn.commit()
            finally:
                conn.close()

    def recall_fact(self, key: str):
        """Exact lookup by key (case-insensitive). Touches last_accessed."""
        key = key.strip().lower()
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT key, value, source, confidence FROM facts WHERE key = ?", (key,)
            ).fetchone()
            if row is not None:
                conn.execute("UPDATE facts SET last_accessed_at = ? WHERE key = ?", (_now(), key))
                conn.commit()
            return dict(row) if row else None
        finally:
            conn.close()

    def search_facts(self, query: str, limit: int = 5):
        """Substring search over keys and values, then a close-match pass
        over keys. Returns a list of fact dicts, best first."""
        query = query.strip().lower()
        if not query:
            return []

        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT key, value, source, confidence FROM facts
                WHERE key LIKE ? OR value LIKE ?
                ORDER BY confidence DESC, key LIMIT ?
                """,
                (f"%{query}%", f"%{query}%", limit),
            ).fetchall()
            results = [dict(r) for r in rows]
            if results:
                return results

            keys = [r["key"] for r in conn.execute("SELECT key FROM facts").fetchall()]
        finally:
            conn.close()

        close = difflib.get_close_matches(query, keys, n=limit, cutoff=0.5)
        out = []
        for k in close:
            fact = self.recall_fact(k)
            if fact:
                out.append(fact)
        return out

    def forget_fact(self, key: str) -> bool:
        key = key.strip().lower()
        with self._write_lock:
            conn = self._connect()
            try:
                cur = conn.execute("DELETE FROM facts WHERE key = ?", (key,))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    # ---------------------------------------------------------- episodes
    def log_episode(self, summary: str, category: str = None, payload: dict = None) -> int:
        """Record an event. Returns the new episode id."""
        if not summary or not summary.strip():
            raise ValueError("episode summary cannot be empty")
        with self._write_lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    "INSERT INTO episodes (ts, category, summary, payload) VALUES (?, ?, ?, ?)",
                    (_now(), category, summary.strip(), json.dumps(payload) if payload else None),
                )
                conn.commit()
                return cur.lastrowid
            finally:
                conn.close()

    def recent_episodes(self, limit: int = 20, category: str = None):
        conn = self._connect()
        try:
            if category:
                rows = conn.execute(
                    "SELECT * FROM episodes WHERE category = ? ORDER BY id DESC LIMIT ?",
                    (category, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM episodes ORDER BY id DESC LIMIT ?", (limit,)
                ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def search_episodes(self, query: str, limit: int = 20):
        query = query.strip().lower()
        if not query:
            return []
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM episodes WHERE summary LIKE ? OR category LIKE ? ORDER BY id DESC LIMIT ?",
                (f"%{query}%", f"%{query}%", limit),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    # ------------------------------------------------------- preferences
    def set_preference(self, key: str, value) -> None:
        key = key.strip().lower()
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO preferences (key, value, updated_at) VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (key, str(value), _now()),
                )
                conn.commit()
            finally:
                conn.close()

    def get_preference(self, key: str, default=None):
        key = key.strip().lower()
        conn = self._connect()
        try:
            row = conn.execute("SELECT value FROM preferences WHERE key = ?", (key,)).fetchone()
            return row["value"] if row else default
        finally:
            conn.close()

    # ------------------------------------------------------------- skills
    def record_skill(self, name: str, origin: str, source: str = None, ref: str = None,
                     sha256: str = None, permissions: list = None, status: str = "pending") -> None:
        """Register a skill with its provenance. `origin` is one of
        'user' | 'generated' | 'github' | 'huggingface'."""
        name = name.strip().lower()
        if not name:
            raise ValueError("skill name cannot be empty")
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO skills
                        (name, origin, source, ref, sha256, permissions, status, installed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(name) DO UPDATE SET
                        origin = excluded.origin,
                        source = excluded.source,
                        ref = excluded.ref,
                        sha256 = excluded.sha256,
                        permissions = excluded.permissions,
                        status = excluded.status
                    """,
                    (
                        name, origin, source, ref, sha256,
                        json.dumps(permissions) if permissions else None,
                        status, _now() if status == "installed" else None,
                    ),
                )
                conn.commit()
            finally:
                conn.close()

    def update_skill_status(self, name: str, status: str, last_error: str = None,
                            tests_passed: int = None, tests_total: int = None,
                            rollback: bool = False) -> None:
        name = name.strip().lower()
        with self._write_lock:
            conn = self._connect()
            try:
                sets = ["status = ?"]
                params = [status]
                if last_error is not None:
                    sets.append("last_error = ?")
                    params.append(last_error)
                if tests_passed is not None:
                    sets.append("tests_passed = ?")
                    params.append(int(tests_passed))
                if tests_total is not None:
                    sets.append("tests_total = ?")
                    params.append(int(tests_total))
                if rollback:
                    sets.append("rollbacks = rollbacks + 1")
                if status == "installed":
                    sets.append("installed_at = ?")
                    params.append(_now())
                params.append(name)
                conn.execute(f"UPDATE skills SET {', '.join(sets)} WHERE name = ?", params)
                conn.commit()
            finally:
                conn.close()

    def get_skill(self, name: str):
        name = name.strip().lower()
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM skills WHERE name = ?", (name,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def list_skills(self):
        conn = self._connect()
        try:
            rows = conn.execute("SELECT * FROM skills ORDER BY name").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()
