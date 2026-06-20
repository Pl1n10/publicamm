"""SQLite storage. One file, two tables: ``schools`` (universe) and
``check_results`` (latest crawl outcome per school)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS schools (
    code            TEXT PRIMARY KEY,   -- CodiceScuola (meccanografico)
    ref_code        TEXT,               -- CodiceIstitutoRiferimento
    name            TEXT NOT NULL,
    comune          TEXT,
    provincia       TEXT,
    regione         TEXT,
    grado           TEXT,
    email           TEXT,
    pec             TEXT,
    site_url_raw    TEXT,               -- as found in the CSV
    site_url        TEXT                -- normalized, fetchable (NULL if missing)
);
CREATE INDEX IF NOT EXISTS idx_schools_name ON schools(name);
CREATE INDEX IF NOT EXISTS idx_schools_regione ON schools(regione);

CREATE TABLE IF NOT EXISTS check_results (
    code              TEXT PRIMARY KEY REFERENCES schools(code),
    checked_url       TEXT,             -- URL actually fetched
    footer_link_present INTEGER,        -- 0/1
    declaration_url   TEXT,
    objectives_url    TEXT,
    classification    TEXT,             -- red | green | unknown  (yellow is phase 2)
    reason            TEXT,             -- machine reason code
    evidence          TEXT,             -- JSON: urls checked, links found, error
    http_status       INTEGER,
    checked_at        TEXT              -- ISO 8601 UTC
);
CREATE INDEX IF NOT EXISTS idx_results_class ON check_results(classification);
"""


def connect(db_path: Path | str | None = None) -> sqlite3.Connection:
    # check_same_thread=False: FastAPI may run a request's sync DB calls on a
    # different threadpool thread than the one that opened the connection. We use
    # short-lived per-request connections + WAL, so this is safe.
    conn = sqlite3.connect(str(db_path or config.DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()
