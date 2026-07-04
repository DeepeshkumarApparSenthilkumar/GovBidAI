"""
SQLite persistence layer for GovBid.AI.
Stores tracked opportunities and generated proposal drafts locally.
"""

import os
import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(os.getenv("GOVBID_DB_PATH", "data/govbid.db"))


def init_db() -> None:
    """Initialize database schema (idempotent)."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS opportunities (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                notice_id     TEXT UNIQUE NOT NULL,
                title         TEXT NOT NULL,
                agency        TEXT,
                naics_code    TEXT,
                set_aside     TEXT,
                type          TEXT,
                posted_date   TEXT,
                deadline      TEXT,
                location      TEXT,
                estimated_value REAL,
                description   TEXT,
                contact_email TEXT,
                contact_name  TEXT,
                ui_link       TEXT,
                status        TEXT DEFAULT 'tracking',
                win_score     REAL,
                notes         TEXT,
                created_at    TEXT DEFAULT (datetime('now')),
                updated_at    TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS proposals (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                opportunity_id  INTEGER REFERENCES opportunities(id),
                section         TEXT NOT NULL,
                content         TEXT NOT NULL,
                version         INTEGER DEFAULT 1,
                created_at      TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS searches (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                query       TEXT NOT NULL,
                naics_code  TEXT,
                results_count INTEGER,
                created_at  TEXT DEFAULT (datetime('now'))
            );
        """)


def save_opportunity(opp: dict) -> int:
    """
    Insert or update an opportunity. Returns the row ID.
    """
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT INTO opportunities (
                notice_id, title, agency, naics_code, set_aside, type,
                posted_date, deadline, location, estimated_value, description,
                contact_email, contact_name, ui_link
            ) VALUES (
                :noticeId, :title, :agency, :naicsCode, :setAside, :type,
                :postedDate, :responseDeadLine, :location, :estimatedValue, :description,
                :contactEmail, :contactName, :uiLink
            )
            ON CONFLICT(notice_id) DO UPDATE SET
                updated_at = datetime('now'),
                title = excluded.title,
                deadline = excluded.deadline
        """, opp)
        row = conn.execute(
            "SELECT id FROM opportunities WHERE notice_id = ?", (opp["noticeId"],)
        ).fetchone()
        return row[0] if row else -1


def get_all_opportunities(status: str = None) -> list[dict]:
    """Return all tracked opportunities, optionally filtered by status."""
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        if status:
            rows = conn.execute(
                "SELECT * FROM opportunities WHERE status = ? ORDER BY deadline ASC", (status,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM opportunities ORDER BY deadline ASC"
            ).fetchall()
        return [dict(r) for r in rows]


def update_opportunity_status(notice_id: str, status: str, notes: str = "") -> None:
    """Update the status of a tracked opportunity."""
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            UPDATE opportunities
            SET status = ?, notes = ?, updated_at = datetime('now')
            WHERE notice_id = ?
        """, (status, notes, notice_id))


def update_win_score(notice_id: str, score: float) -> None:
    """Store the AI-computed win probability score."""
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            UPDATE opportunities
            SET win_score = ?, updated_at = datetime('now')
            WHERE notice_id = ?
        """, (score, notice_id))


def save_proposal_section(opportunity_id: int, section: str, content: str) -> None:
    """Persist a generated proposal section."""
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        # Bump version if section already exists
        existing = conn.execute("""
            SELECT MAX(version) FROM proposals
            WHERE opportunity_id = ? AND section = ?
        """, (opportunity_id, section)).fetchone()[0]
        version = (existing or 0) + 1
        conn.execute("""
            INSERT INTO proposals (opportunity_id, section, content, version)
            VALUES (?, ?, ?, ?)
        """, (opportunity_id, section, content, version))


def get_proposal_sections(opportunity_id: int) -> list[dict]:
    """Get all saved proposal sections for an opportunity."""
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("""
            SELECT section, content, version, created_at
            FROM proposals
            WHERE opportunity_id = ?
            ORDER BY section, version DESC
        """, (opportunity_id,)).fetchall()
        return [dict(r) for r in rows]


def log_search(query: str, naics_code: str, results_count: int) -> None:
    """Log search activity for analytics."""
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            INSERT INTO searches (query, naics_code, results_count)
            VALUES (?, ?, ?)
        """, (query, naics_code, results_count))


def get_pipeline_summary() -> dict:
    """Return a summary of all tracked opportunities by status."""
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute("""
            SELECT status, COUNT(*) as count, SUM(estimated_value) as total_value
            FROM opportunities
            GROUP BY status
        """).fetchall()
        by_status = {r[0]: {"count": r[1], "total_value": r[2] or 0} for r in rows}
        total = sum(v["count"] for v in by_status.values())
        return {"total": total, "by_status": by_status}
