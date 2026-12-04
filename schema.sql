-- Postgres schema for the helpdesk tickets table.
-- Run: psql "$DATABASE_URL" -f schema.sql
-- The demo runs on SQLite (see db.py) so it works without a Postgres
-- server; the table shape is identical in both.

CREATE TABLE IF NOT EXISTS tickets (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('HR', 'IT', 'Expenses', 'General')),
    description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'closed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
