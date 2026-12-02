"""SQLite store. One row per message, holding the prediction and what happened to it."""
import sqlite3
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id        TEXT UNIQUE,
    received_at       TEXT,
    sender            TEXT,
    subject           TEXT,
    body              TEXT,
    predicted         TEXT,
    confidence        REAL,
    final_department  TEXT,
    status            TEXT,     -- forwarded | review | corrected
    corrected_at      TEXT
);
CREATE INDEX IF NOT EXISTS idx_status ON messages(status);
"""


@contextmanager
def conn():
    c = sqlite3.connect(config.DB_PATH)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init():
    with conn() as c:
        c.executescript(SCHEMA)


def seen(message_id):
    with conn() as c:
        return c.execute("SELECT 1 FROM messages WHERE message_id=?",
                         (message_id,)).fetchone() is not None


def add(**kw):
    cols = ", ".join(kw)
    marks = ", ".join("?" for _ in kw)
    with conn() as c:
        c.execute(f"INSERT OR IGNORE INTO messages ({cols}) VALUES ({marks})",
                  tuple(kw.values()))


def recent(limit=200, status=None):
    q = "SELECT * FROM messages"
    args = []
    if status:
        q += " WHERE status=?"
        args.append(status)
    q += " ORDER BY id DESC LIMIT ?"
    args.append(limit)
    with conn() as c:
        return [dict(r) for r in c.execute(q, args).fetchall()]


def correct(msg_id, department):
    """A human reassigns a message. The correction is kept as labelled data."""
    with conn() as c:
        c.execute("UPDATE messages SET final_department=?, status='corrected', "
                  "corrected_at=datetime('now') WHERE id=?", (department, msg_id))


def stats():
    with conn() as c:
        rows = c.execute("SELECT status, COUNT(*) n FROM messages GROUP BY status").fetchall()
        total = c.execute("SELECT COUNT(*) n FROM messages").fetchone()["n"]
    d = {r["status"]: r["n"] for r in rows}
    d["total"] = total
    return d
