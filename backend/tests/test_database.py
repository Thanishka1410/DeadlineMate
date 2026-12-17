"""Database schema, migrations, and repository tests."""

from datetime import timedelta
import sqlite3

import pytest

from app.database.connection import DatabaseConnectionManager
from app.database.repository import (
    SQLiteIntegrationRepository,
    SQLiteNotificationRepository,
    SQLiteProcessedSourceRepository,
    SQLiteTaskRepository,
    SQLiteUserRepository,
)
from app.models.task import (
    TaskCategory,
    TaskEntity,
    TaskPriority,
    TaskSource,
    TaskStatus,
)
from app.models.user import NotificationEntity, ProcessedSourceEntity
from app.utils.date_parser import utc_now


def test_migrations_create_all_required_tables_and_defaults(
    db_manager: DatabaseConnectionManager,
) -> None:
    with db_manager.connect() as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    table_names = {row["name"] for row in rows}
    assert {
        "users",
        "tasks",
        "integrations",
        "notifications",
        "processed_sources",
        "schema_migrations",
    }.issubset(table_names)

    user_repo = SQLiteUserRepository(db_manager)
    default_user = user_repo.get_default_user()
    assert default_user is not None
    assert default_user.timezone == "Asia/Kolkata"

    integration_repo = SQLiteIntegrationRepository(db_manager)
    providers = {item.provider for item in integration_repo.list_all()}
    assert providers == {"gmail", "google_classroom"}


def test_task_crud_and_mark_overdue(db_manager: DatabaseConnectionManager) -> None:
    repo = SQLiteTaskRepository(db_manager)
    now = utc_now()
    past_deadline = (now - timedelta(hours=3)).isoformat()
    future_deadline = (now + timedelta(days=2)).isoformat()

    overdue_candidate = TaskEntity(
        id="task-1",
        title="DBMS Assignment 1",
        subject="DBMS",
        description="Complete ER diagram",
        deadline=past_deadline,
        category=TaskCategory.ASSIGNMENT,
        priority=TaskPriority.HIGH,
        status=TaskStatus.NOT_STARTED,
        source=TaskSource.MANUAL,
        source_reference=None,
        confidence=1.0,
        created_at=now.isoformat(),
        updated_at=now.isoformat(),
    )
    upcoming_task = TaskEntity(
        id="task-2",
        title="CN Lab Record",
        subject="CN",
        description="Write experiment 3",
        deadline=future_deadline,
        category=TaskCategory.LAB_RECORD,
        priority=TaskPriority.MEDIUM,
        status=TaskStatus.IN_PROGRESS,
        source=TaskSource.GMAIL,
        source_reference="gmail://msg-1",
        confidence=0.92,
        created_at=now.isoformat(),
        updated_at=now.isoformat(),
    )

    repo.create(overdue_candidate)
    repo.create(upcoming_task)

    marked = repo.mark_overdue_before(
        cutoff_iso=now.isoformat(),
        updated_at_iso=now.isoformat(),
    )
    assert marked == 1

    fetched_1 = repo.get_by_id("task-1")
    fetched_2 = repo.get_by_id("task-2")
    assert fetched_1 is not None and fetched_1.status == TaskStatus.OVERDUE
    assert fetched_2 is not None and fetched_2.status == TaskStatus.IN_PROGRESS

    assert repo.delete("task-2") is True
    assert repo.get_by_id("task-2") is None


def test_notifications_cascade_on_task_delete_and_processed_sources(
    db_manager: DatabaseConnectionManager,
) -> None:
    task_repo = SQLiteTaskRepository(db_manager)
    notif_repo = SQLiteNotificationRepository(db_manager)
    source_repo = SQLiteProcessedSourceRepository(db_manager)
    now = utc_now()

    task_repo.create(
        TaskEntity(
            id="task-cascade",
            title="OS Seminar",
            subject="OS",
            description="",
            deadline=(now + timedelta(days=3)).isoformat(),
            category=TaskCategory.SEMINAR,
            priority=TaskPriority.MEDIUM,
            status=TaskStatus.NOT_STARTED,
            source=TaskSource.MANUAL,
            source_reference=None,
            confidence=1.0,
            created_at=now.isoformat(),
            updated_at=now.isoformat(),
        )
    )
    notif_repo.create(
        NotificationEntity(
            id="notif-1",
            task_id="task-cascade",
            scheduled_at=(now + timedelta(days=2)).isoformat(),
            notification_type="one_day_before",
            delivery_status="pending",
        )
    )
    assert len(notif_repo.list_for_task("task-cascade")) == 1

    task_repo.delete("task-cascade")
    assert len(notif_repo.list_for_task("task-cascade")) == 0

    source_repo.record(
        ProcessedSourceEntity(
            id="ps-1",
            provider="gmail",
            source_id="msg-101",
            processed_at=now.isoformat(),
            content_fingerprint="abc123",
        )
    )
    assert source_repo.exists("gmail", "msg-101") is True
    assert source_repo.exists("gmail", "msg-999") is False
