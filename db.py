"""Ticket storage.

Postgres is the real backend: set DATABASE_URL to a Postgres URL and
install psycopg (see requirements.txt) and tickets are stored there,
using schema.sql. Without DATABASE_URL the same table shape is kept in
a local SQLite file (tickets.db, git-ignored) so the demo runs anywhere
with no server and no API key — the same fallback idea as the RAG
retriever, which needs no embeddings service.
"""
import os
import sqlite3

SCHEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
)
"""


def _sqlite_conn():
    conn = sqlite3.connect(os.path.join(os.path.dirname(__file__), "tickets.db"))
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA_SQLITE)
    conn.commit()
    return conn


def _postgres_conn():
    import psycopg  # only imported when DATABASE_URL is set

    conn = psycopg.connect(os.environ["DATABASE_URL"])
    with open(os.path.join(os.path.dirname(__file__), "schema.sql")) as f:
        conn.execute(f.read())
    conn.commit()
    return conn


def get_conn():
    if os.environ.get("DATABASE_URL"):
        return _postgres_conn()
    return _sqlite_conn()


def create_ticket(title, category, description):
    """Insert a ticket; returns its id. Works on both backends."""
    if os.environ.get("DATABASE_URL"):
        conn = _postgres_conn()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO tickets (title, category, description) "
                "VALUES (%s, %s, %s) RETURNING id",
                (title, category, description),
            )
            ticket_id = cur.fetchone()[0]
        conn.commit()
        conn.close()
        return ticket_id
    conn = _sqlite_conn()
    cur = conn.execute(
        "INSERT INTO tickets (title, category, description) VALUES (?, ?, ?)",
        (title, category, description),
    )
    conn.commit()
    ticket_id = cur.lastrowid
    conn.close()
    return ticket_id


def list_tickets(limit=20):
    if os.environ.get("DATABASE_URL"):
        conn = _postgres_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, title, category, status, created_at FROM tickets "
                "ORDER BY id DESC LIMIT %s",
                (limit,),
            )
            rows = [dict(zip(("id", "title", "category", "status", "created_at"), r))
                    for r in cur.fetchall()]
        conn.close()
        return rows
    conn = _sqlite_conn()
    rows = conn.execute(
        "SELECT id, title, category, status, created_at FROM tickets "
        "ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
