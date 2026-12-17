"""Versioned SQLite schema migrations."""

import logging
import sqlite3
from typing import Callable, List, Tuple

from app.database.connection import DatabaseConnectionManager
from app.utils.date_parser import utc_now_iso

logger = logging.getLogger(__name__)


def _migration_001_initial_schema(conn: sqlite3.Connection, default_tz: str) -> None:
    """Create initial tables, constraints, and indexes."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            timezone TEXT NOT NULL DEFAULT 'UTC',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            subject TEXT NOT NULL DEFAULT 'General',
            description TEXT NOT NULL DEFAULT '',
            deadline TEXT NULL,
            category TEXT NOT NULL DEFAULT 'Other',
            priority TEXT NOT NULL DEFAULT 'Medium',
            status TEXT NOT NULL DEFAULT 'Not Started',
            source TEXT NOT NULL DEFAULT 'Manual',
            source_reference TEXT NULL,
            confidence REAL NOT NULL DEFAULT 1.0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_tasks_deadline ON tasks(deadline);
        CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
        CREATE INDEX IF NOT EXISTS idx_tasks_subject ON tasks(subject);
        CREATE INDEX IF NOT EXISTS idx_tasks_category ON tasks(category);
        CREATE INDEX IF NOT EXISTS idx_tasks_created_at ON tasks(created_at);

        CREATE TABLE IF NOT EXISTS integrations (
            id TEXT PRIMARY KEY,
            provider TEXT NOT NULL UNIQUE,
            connection_status TEXT NOT NULL DEFAULT 'disconnected',
            last_sync_at TEXT NULL,
            credential_reference TEXT NULL
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id TEXT PRIMARY KEY,
            task_id TEXT NOT NULL,
            scheduled_at TEXT NOT NULL,
            notification_type TEXT NOT NULL,
            delivery_status TEXT NOT NULL DEFAULT 'pending',
            FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_notifications_task_id ON notifications(task_id);
        CREATE INDEX IF NOT EXISTS idx_notifications_scheduled_at ON notifications(scheduled_at);

        CREATE TABLE IF NOT EXISTS processed_sources (
            id TEXT PRIMARY KEY,
            provider TEXT NOT NULL,
            source_id TEXT NOT NULL,
            processed_at TEXT NOT NULL,
            content_fingerprint TEXT NOT NULL,
            UNIQUE(provider, source_id)
        );

        CREATE INDEX IF NOT EXISTS idx_processed_sources_lookup
            ON processed_sources(provider, source_id);
        """
    )

    now = utc_now_iso()
    conn.execute(
        """
        INSERT OR IGNORE INTO users (id, name, email, timezone, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        ("default-student", "Student", "student@deadlinemate.local", default_tz, now),
    )

    for provider_id, provider_name in [
        ("int-gmail", "gmail"),
        ("int-classroom", "google_classroom"),
    ]:
        conn.execute(
            """
            INSERT OR IGNORE INTO integrations
                (id, provider, connection_status, last_sync_at, credential_reference)
            VALUES (?, ?, 'disconnected', NULL, NULL)
            """,
            (provider_id, provider_name),
        )


def _migration_002_extraction_reviews(conn: sqlite3.Connection, _default_tz: str) -> None:
    """Create extraction_reviews table for medium/low confidence AI candidates."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS extraction_reviews (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            subject TEXT NOT NULL DEFAULT 'General',
            description TEXT NOT NULL DEFAULT '',
            deadline TEXT NULL,
            category TEXT NOT NULL DEFAULT 'Other',
            priority TEXT NOT NULL DEFAULT 'Medium',
            source TEXT NOT NULL DEFAULT 'AI Text',
            source_reference TEXT NULL,
            confidence REAL NOT NULL DEFAULT 0.5,
            confidence_tier TEXT NOT NULL DEFAULT 'medium',
            ambiguity_notes TEXT NULL,
            raw_excerpt TEXT NOT NULL DEFAULT '',
            review_status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_extraction_reviews_status
            ON extraction_reviews(review_status, created_at);
        """
    )


MIGRATIONS: List[Tuple[int, str, Callable[[sqlite3.Connection, str], None]]] = [
    (1, "initial_schema", _migration_001_initial_schema),
    (2, "extraction_reviews", _migration_002_extraction_reviews),
]


def run_migrations(
    db_manager: DatabaseConnectionManager,
    default_timezone: str = "Asia/Kolkata",
) -> None:
    """Apply all pending SQLite schema migrations idempotently."""
    with db_manager.connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                applied_at TEXT NOT NULL
            );
            """
        )
        applied_rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
        applied_versions = {row["version"] for row in applied_rows}

        for version, name, migration_fn in MIGRATIONS:
            if version in applied_versions:
                continue
            logger.info("Applying database migration %03d (%s)", version, name)
            migration_fn(conn, default_timezone)
            conn.execute(
                """
                INSERT INTO schema_migrations (version, name, applied_at)
                VALUES (?, ?, ?)
                """,
                (version, name, utc_now_iso()),
            )
