"""
GhostTab Database Layer
SQLite persistence for browsing sessions and analytics
"""

import sqlite3
import os
from pathlib import Path

DB_PATH = Path(__file__).parent / "ghosttab.db"


def get_conn() -> sqlite3.Connection:
    """Return a thread-safe SQLite connection with row factory enabled"""
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")       # Write-Ahead Logging for concurrency
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Create all tables if they don't exist"""
    with get_conn() as conn:
        conn.executescript("""
            -- Raw browsing sessions (one row per tab focus period)
            CREATE TABLE IF NOT EXISTS browsing_sessions (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                session_key   TEXT NOT NULL,          -- client-side session identifier
                domain        TEXT NOT NULL,
                url           TEXT,
                category      TEXT DEFAULT 'uncategorized',
                start_time    INTEGER NOT NULL,        -- epoch ms
                end_time      INTEGER,
                duration_sec  INTEGER DEFAULT 0,
                created_at    INTEGER DEFAULT (strftime('%s','now') * 1000)
            );

            -- Aggregated daily snapshots per domain
            CREATE TABLE IF NOT EXISTS domain_stats (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                date          TEXT NOT NULL,           -- YYYY-MM-DD
                domain        TEXT NOT NULL,
                category      TEXT,
                total_seconds INTEGER DEFAULT 0,
                visit_count   INTEGER DEFAULT 0,
                UNIQUE(date, domain)
            );

            -- Scored session summaries (one row per sync call)
            CREATE TABLE IF NOT EXISTS session_scores (
                id                  INTEGER PRIMARY KEY AUTOINCREMENT,
                session_key         TEXT NOT NULL,
                timestamp           INTEGER NOT NULL,
                focus_score         REAL DEFAULT 0,
                productivity_score  REAL DEFAULT 0,
                distraction_score   REAL DEFAULT 0,
                burnout_probability REAL DEFAULT 0,
                tab_switch_count    INTEGER DEFAULT 0,
                session_duration_min REAL DEFAULT 0,
                created_at          INTEGER DEFAULT (strftime('%s','now') * 1000)
            );

            -- Indexes for common query patterns
            CREATE INDEX IF NOT EXISTS idx_sessions_domain  ON browsing_sessions(domain);
            CREATE INDEX IF NOT EXISTS idx_sessions_created ON browsing_sessions(created_at);
            CREATE INDEX IF NOT EXISTS idx_domain_stats_date ON domain_stats(date);
            CREATE INDEX IF NOT EXISTS idx_scores_session ON session_scores(session_key);
            CREATE INDEX IF NOT EXISTS idx_scores_ts ON session_scores(timestamp);
        """)
    print(f"[DB] Initialized at {DB_PATH}")


def insert_session(session_key: str, domain: str, url: str, category: str,
                   start_time: int, end_time: int, duration_sec: int):
    """Persist a single browsing session"""
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO browsing_sessions
              (session_key, domain, url, category, start_time, end_time, duration_sec)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (session_key, domain, url, category, start_time, end_time, duration_sec))


def upsert_domain_stats(date: str, domain: str, category: str, seconds: int, visits: int = 1):
    """Atomically accumulate domain usage stats for a given date"""
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO domain_stats (date, domain, category, total_seconds, visit_count)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(date, domain) DO UPDATE SET
                total_seconds = total_seconds + excluded.total_seconds,
                visit_count   = visit_count   + excluded.visit_count,
                category      = excluded.category
        """, (date, domain, category, seconds, visits))


def insert_score_snapshot(session_key: str, timestamp: int, scores: dict):
    """Persist a scored session snapshot"""
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO session_scores
              (session_key, timestamp, focus_score, productivity_score,
               distraction_score, burnout_probability, tab_switch_count, session_duration_min)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            session_key, timestamp,
            scores.get("focusScore", 0),
            scores.get("productivityScore", 0),
            scores.get("distractionScore", 0),
            scores.get("burnoutProbability", 0),
            scores.get("tabSwitchCount", 0),
            scores.get("sessionDurationMin", 0)
        ))


def get_domain_stats_for_range(start_date: str, end_date: str) -> list[dict]:
    """Fetch aggregated domain stats for a date range"""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT domain, category,
                   SUM(total_seconds) AS total_seconds,
                   SUM(visit_count)   AS visit_count
            FROM domain_stats
            WHERE date BETWEEN ? AND ?
            GROUP BY domain
            ORDER BY total_seconds DESC
            LIMIT 50
        """, (start_date, end_date)).fetchall()
        return [dict(r) for r in rows]


def get_score_history(hours: int = 24) -> list[dict]:
    """Fetch score history for the last N hours"""
    since = int((__import__("time").time() - hours * 3600) * 1000)
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT timestamp, focus_score, productivity_score, distraction_score,
                   burnout_probability, tab_switch_count
            FROM session_scores
            WHERE timestamp > ?
            ORDER BY timestamp ASC
        """, (since,)).fetchall()
        return [dict(r) for r in rows]
