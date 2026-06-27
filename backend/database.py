"""
GhostTab Database Layer
SQLite persistence for browsing sessions and analytics
"""

import sqlite3
import datetime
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
                session_key   TEXT NOT NULL,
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
                id                   INTEGER PRIMARY KEY AUTOINCREMENT,
                session_key          TEXT NOT NULL,
                timestamp            INTEGER NOT NULL,
                focus_score          REAL DEFAULT 0,
                productivity_score   REAL DEFAULT 0,
                distraction_score    REAL DEFAULT 0,
                burnout_probability  REAL DEFAULT 0,
                tab_switch_count     INTEGER DEFAULT 0,
                session_duration_min REAL DEFAULT 0,
                created_at           INTEGER DEFAULT (strftime('%s','now') * 1000)
            );

            CREATE INDEX IF NOT EXISTS idx_sessions_domain   ON browsing_sessions(domain);
            CREATE INDEX IF NOT EXISTS idx_sessions_created  ON browsing_sessions(created_at);
            CREATE INDEX IF NOT EXISTS idx_domain_stats_date ON domain_stats(date);
            CREATE INDEX IF NOT EXISTS idx_scores_session    ON session_scores(session_key);
            CREATE INDEX IF NOT EXISTS idx_scores_ts         ON session_scores(timestamp);
        """)
    print(f"[DB] Initialized at {DB_PATH}")


# ─── Write helpers ────────────────────────────────────────────────────────────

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


# ─── Range read helpers (existing) ───────────────────────────────────────────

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


# ─── Single-day helpers (used by reports.py) ──────────────────────────────────

def get_domain_stats_for_date(date: str) -> list[dict]:
    """
    Return all domain rows for exactly one calendar day (YYYY-MM-DD),
    sorted by time spent descending.
    """
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT domain, category, total_seconds, visit_count
            FROM domain_stats
            WHERE date = ?
            ORDER BY total_seconds DESC
        """, (date,)).fetchall()
        return [dict(r) for r in rows]


def get_scores_for_date(date: str) -> list[dict]:
    """
    Return all score snapshots whose timestamp falls within the given
    calendar day (YYYY-MM-DD). Each row includes an integer `hour` field
    (0-23) so the caller can bucket by hour without extra arithmetic.

    Returns list of dicts with keys:
        timestamp, hour, focus_score, productivity_score,
        distraction_score, burnout_probability, tab_switch_count
    """
    day       = datetime.date.fromisoformat(date)
    day_start = int(datetime.datetime(day.year, day.month, day.day, 0,  0,  0).timestamp() * 1000)
    day_end   = int(datetime.datetime(day.year, day.month, day.day, 23, 59, 59).timestamp() * 1000)

    with get_conn() as conn:
        rows = conn.execute("""
            SELECT
                timestamp,
                CAST(strftime('%H', timestamp / 1000, 'unixepoch') AS INTEGER) AS hour,
                focus_score,
                productivity_score,
                distraction_score,
                burnout_probability,
                tab_switch_count
            FROM session_scores
            WHERE timestamp BETWEEN ? AND ?
            ORDER BY timestamp ASC
        """, (day_start, day_end)).fetchall()
        return [dict(r) for r in rows]


def get_scores_for_date_range(start_date: str, end_date: str) -> list[dict]:
    """
    Return per-day averages across a date range. Used by the weekly report.

    Returns list of dicts with keys:
        date, avg_focus, avg_productivity, avg_distraction,
        avg_burnout, total_tab_switches, snapshot_count
    """
    start_day = datetime.date.fromisoformat(start_date)
    end_day   = datetime.date.fromisoformat(end_date)
    range_start = int(datetime.datetime(start_day.year, start_day.month, start_day.day,  0,  0,  0).timestamp() * 1000)
    range_end   = int(datetime.datetime(end_day.year,   end_day.month,   end_day.day,   23, 59, 59).timestamp() * 1000)

    with get_conn() as conn:
        rows = conn.execute("""
            SELECT
                date(timestamp / 1000, 'unixepoch') AS date,
                AVG(focus_score)         AS avg_focus,
                AVG(productivity_score)  AS avg_productivity,
                AVG(distraction_score)   AS avg_distraction,
                AVG(burnout_probability) AS avg_burnout,
                SUM(tab_switch_count)    AS total_tab_switches,
                COUNT(*)                 AS snapshot_count
            FROM session_scores
            WHERE timestamp BETWEEN ? AND ?
            GROUP BY date(timestamp / 1000, 'unixepoch')
            ORDER BY date ASC
        """, (range_start, range_end)).fetchall()
        return [dict(r) for r in rows]


def get_active_session() -> dict | None:
    """Most recently opened browsing session that hasn't ended yet (the live tab)."""
    with get_conn() as conn:
        row = conn.execute("""
            SELECT session_key, domain, category, url, start_time
            FROM browsing_sessions
            WHERE end_time IS NULL
            ORDER BY start_time DESC
            LIMIT 1
        """).fetchone()
        return dict(row) if row else None


def get_latest_score() -> dict | None:
    """Most recent score snapshot, regardless of session."""
    with get_conn() as conn:
        row = conn.execute("""
            SELECT * FROM session_scores
            ORDER BY timestamp DESC
            LIMIT 1
        """).fetchone()
        return dict(row) if row else None


def get_today_domain_stats(limit: int = 5) -> list[dict]:
    """Today's domain stats, sorted by time spent — feeds the top-domains widget."""
    today = datetime.date.today().isoformat()
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT domain, category, total_seconds, visit_count
            FROM domain_stats
            WHERE date = ?
            ORDER BY total_seconds DESC
            LIMIT ?
        """, (today, limit)).fetchall()
        return [dict(r) for r in rows]


def get_today_category_breakdown() -> dict:
    """{category: seconds} totals for today — feeds the category chart."""
    today = datetime.date.today().isoformat()
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT category, SUM(total_seconds) AS seconds
            FROM domain_stats
            WHERE date = ?
            GROUP BY category
        """, (today,)).fetchall()
        return {r["category"]: r["seconds"] for r in rows}


def reset_current_session() -> bool:
    """
    Clear only the active/live session: deletes the open browsing_sessions
    row and any session_scores tied to that exact session_key. Leaves
    domain_stats and every already-closed session untouched.
    """
    with get_conn() as conn:
        active = conn.execute("""
            SELECT session_key FROM browsing_sessions
            WHERE end_time IS NULL
            ORDER BY start_time DESC LIMIT 1
        """).fetchone()
        if not active:
            return False
        session_key = active["session_key"]
        conn.execute("DELETE FROM browsing_sessions WHERE session_key = ?", (session_key,))
        conn.execute("DELETE FROM session_scores WHERE session_key = ?", (session_key,))
        return True