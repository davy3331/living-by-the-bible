"""Optional local reflection history in a separate SQLite file (NS-7).

Nothing is saved unless the user asks (--save). The history file is separate from the
corpus database, so the corpus can be shared or rebuilt without personal data.
"""

from contextlib import closing
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import sqlite3


def default_path():
    base = os.environ.get("LIVINGBIBLE_HOME") or os.path.join(
        os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "livingbible")
    return Path(base) / "history.sqlite"


def _connect(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    try:
        if db.execute("""
            SELECT 1 FROM sqlite_schema WHERE type = 'table'
            AND lower(name) IN ('corpus', 'source_files', 'verse_text', 'crosswalk', 'verse_fts')
        """).fetchone():
            raise ValueError("A corpus database cannot be used as a history file.")
        db.execute("""CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, case_text TEXT NOT NULL,
            provider TEXT NOT NULL, external_sent INTEGER NOT NULL, result_json TEXT NOT NULL)""")
    except (sqlite3.Error, ValueError):
        db.close()
        raise
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return db


def save(path, case_text, result, provider_name, external_sent, *, corpus_path=None):
    if corpus_path is not None:
        same_path = os.path.realpath(path) == os.path.realpath(corpus_path)
        if same_path or (os.path.exists(path) and os.path.exists(corpus_path) and os.path.samefile(path, corpus_path)):
            raise ValueError("The history path points to the corpus database.")
    with closing(_connect(path)) as db, db:
        cursor = db.execute(
            "INSERT INTO sessions (created_at, case_text, provider, external_sent, result_json) VALUES (?, ?, ?, ?, ?)",
            (datetime.now(UTC).isoformat(timespec="seconds"), case_text, provider_name, int(external_sent),
             json.dumps(result, ensure_ascii=False)))
        return cursor.lastrowid


def list_sessions(path):
    if not Path(path).exists():
        return []
    with _connect(path) as db:
        return [{"id": r[0], "created_at": r[1], "preview": r[2][:60].replace("\n", " "), "provider": r[3],
                 "external_sent": bool(r[4])}
                for r in db.execute("SELECT id, created_at, case_text, provider, external_sent FROM sessions ORDER BY id")]


def get_session(path, session_id):
    if not Path(path).exists():
        return None
    with _connect(path) as db:
        row = db.execute("SELECT case_text, result_json FROM sessions WHERE id = ?", (session_id,)).fetchone()
    return {"case_text": row[0], "result": json.loads(row[1])} if row else None


def delete_session(path, session_id):
    if not Path(path).exists():
        return False
    with _connect(path) as db:
        return db.execute("DELETE FROM sessions WHERE id = ?", (session_id,)).rowcount > 0


def purge(path):
    """Delete the whole history file."""
    path = Path(path)
    if path.exists():
        path.unlink()
        return True
    return False
