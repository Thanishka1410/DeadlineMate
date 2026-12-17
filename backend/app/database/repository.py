"""Repository abstractions and SQLite implementations for maintainable persistence."""

from abc import ABC, abstractmethod
import sqlite3
from typing import List, Optional

from app.database.connection import DatabaseConnectionManager
from app.models.task import (
    ExtractionReviewEntity,
    TaskCategory,
    TaskEntity,
    TaskPriority,
    TaskSource,
    TaskStatus,
)
from app.models.user import (
    IntegrationEntity,
    NotificationEntity,
    ProcessedSourceEntity,
    UserEntity,
)


class TaskRepository(ABC):
    """Storage-agnostic contract for task persistence (SQLite local or cloud sync)."""

    @abstractmethod
    def create(self, task: TaskEntity) -> TaskEntity:
        raise NotImplementedError

    @abstractmethod
    def get_by_id(self, task_id: str) -> Optional[TaskEntity]:
        raise NotImplementedError

    @abstractmethod
    def list_all(
        self,
        status: Optional[TaskStatus] = None,
        category: Optional[TaskCategory] = None,
        priority: Optional[TaskPriority] = None,
        subject: Optional[str] = None,
        source: Optional[TaskSource] = None,
        search: Optional[str] = None,
    ) -> List[TaskEntity]:
        raise NotImplementedError

    @abstractmethod
    def update(self, task: TaskEntity) -> TaskEntity:
        raise NotImplementedError

    @abstractmethod
    def delete(self, task_id: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def mark_overdue_before(self, cutoff_iso: str, updated_at_iso: str) -> int:
        raise NotImplementedError

    @abstractmethod
    def count(self) -> int:
        raise NotImplementedError


class UserRepository(ABC):
    """Storage-agnostic contract for user profile persistence."""

    @abstractmethod
    def get_default_user(self) -> Optional[UserEntity]:
        raise NotImplementedError

    @abstractmethod
    def upsert_user(self, user: UserEntity) -> UserEntity:
        raise NotImplementedError


class IntegrationRepository(ABC):
    """Storage-agnostic contract for integration connection tracking."""

    @abstractmethod
    def list_all(self) -> List[IntegrationEntity]:
        raise NotImplementedError

    @abstractmethod
    def get_by_provider(self, provider: str) -> Optional[IntegrationEntity]:
        raise NotImplementedError

    @abstractmethod
    def upsert(self, integration: IntegrationEntity) -> IntegrationEntity:
        raise NotImplementedError


class NotificationRepository(ABC):
    """Storage-agnostic contract for scheduled notifications."""

    @abstractmethod
    def list_for_task(self, task_id: str) -> List[NotificationEntity]:
        raise NotImplementedError

    @abstractmethod
    def create(self, notification: NotificationEntity) -> NotificationEntity:
        raise NotImplementedError

    @abstractmethod
    def delete_for_task(self, task_id: str) -> int:
        raise NotImplementedError


class ProcessedSourceRepository(ABC):
    """Storage-agnostic contract for deduplicating processed external sources."""

    @abstractmethod
    def exists(self, provider: str, source_id: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def record(self, item: ProcessedSourceEntity) -> ProcessedSourceEntity:
        raise NotImplementedError


class ExtractionReviewRepository(ABC):
    """Storage-agnostic contract for medium/low confidence AI extraction reviews."""

    @abstractmethod
    def create(self, review: ExtractionReviewEntity) -> ExtractionReviewEntity:
        raise NotImplementedError

    @abstractmethod
    def list_pending(self) -> List[ExtractionReviewEntity]:
        raise NotImplementedError

    @abstractmethod
    def get_by_id(self, review_id: str) -> Optional[ExtractionReviewEntity]:
        raise NotImplementedError

    @abstractmethod
    def update_status(self, review_id: str, review_status: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def delete(self, review_id: str) -> bool:
        raise NotImplementedError


def _row_to_task(row: sqlite3.Row) -> TaskEntity:
    return TaskEntity(
        id=row["id"],
        title=row["title"],
        subject=row["subject"],
        description=row["description"],
        deadline=row["deadline"],
        category=TaskCategory(row["category"]),
        priority=TaskPriority(row["priority"]),
        status=TaskStatus(row["status"]),
        source=TaskSource(row["source"]),
        source_reference=row["source_reference"],
        confidence=float(row["confidence"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


class SQLiteTaskRepository(TaskRepository):
    """SQLite implementation of TaskRepository."""

    def __init__(self, db_manager: DatabaseConnectionManager) -> None:
        self.db_manager = db_manager

    def create(self, task: TaskEntity) -> TaskEntity:
        with self.db_manager.connect() as conn:
            conn.execute(
                """
                INSERT INTO tasks (
                    id, title, subject, description, deadline, category,
                    priority, status, source, source_reference, confidence,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task.id,
                    task.title,
                    task.subject,
                    task.description,
                    task.deadline,
                    task.category.value,
                    task.priority.value,
                    task.status.value,
                    task.source.value,
                    task.source_reference,
                    task.confidence,
                    task.created_at,
                    task.updated_at,
                ),
            )
        return task

    def get_by_id(self, task_id: str) -> Optional[TaskEntity]:
        with self.db_manager.connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return _row_to_task(row) if row else None

    def list_all(
        self,
        status: Optional[TaskStatus] = None,
        category: Optional[TaskCategory] = None,
        priority: Optional[TaskPriority] = None,
        subject: Optional[str] = None,
        source: Optional[TaskSource] = None,
        search: Optional[str] = None,
    ) -> List[TaskEntity]:
        clauses: List[str] = []
        params: List[object] = []

        if status is not None:
            clauses.append("status = ?")
            params.append(status.value)
        if category is not None:
            clauses.append("category = ?")
            params.append(category.value)
        if priority is not None:
            clauses.append("priority = ?")
            params.append(priority.value)
        if subject:
            clauses.append("LOWER(subject) = LOWER(?)")
            params.append(subject.strip())
        if source is not None:
            clauses.append("source = ?")
            params.append(source.value)
        if search:
            like_term = f"%{search.strip()}%"
            clauses.append("(title LIKE ? OR subject LIKE ? OR description LIKE ?)")
            params.extend([like_term, like_term, like_term])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"""
            SELECT * FROM tasks
            {where_sql}
            ORDER BY
                CASE WHEN status = 'Completed' THEN 1 ELSE 0 END ASC,
                CASE WHEN deadline IS NULL THEN 1 ELSE 0 END ASC,
                deadline ASC,
                created_at DESC
        """
        with self.db_manager.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [_row_to_task(row) for row in rows]

    def update(self, task: TaskEntity) -> TaskEntity:
        with self.db_manager.connect() as conn:
            conn.execute(
                """
                UPDATE tasks
                SET title = ?,
                    subject = ?,
                    description = ?,
                    deadline = ?,
                    category = ?,
                    priority = ?,
                    status = ?,
                    source = ?,
                    source_reference = ?,
                    confidence = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    task.title,
                    task.subject,
                    task.description,
                    task.deadline,
                    task.category.value,
                    task.priority.value,
                    task.status.value,
                    task.source.value,
                    task.source_reference,
                    task.confidence,
                    task.updated_at,
                    task.id,
                ),
            )
        return task

    def delete(self, task_id: str) -> bool:
        with self.db_manager.connect() as conn:
            cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        return cursor.rowcount > 0

    def mark_overdue_before(self, cutoff_iso: str, updated_at_iso: str) -> int:
        with self.db_manager.connect() as conn:
            cursor = conn.execute(
                """
                UPDATE tasks
                SET status = ?, updated_at = ?
                WHERE deadline IS NOT NULL
                  AND deadline < ?
                  AND status IN (?, ?)
                """,
                (
                    TaskStatus.OVERDUE.value,
                    updated_at_iso,
                    cutoff_iso,
                    TaskStatus.NOT_STARTED.value,
                    TaskStatus.IN_PROGRESS.value,
                ),
            )
        return cursor.rowcount

    def count(self) -> int:
        with self.db_manager.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM tasks").fetchone()
        return int(row["cnt"]) if row else 0


class SQLiteUserRepository(UserRepository):
    """SQLite implementation of UserRepository."""

    def __init__(self, db_manager: DatabaseConnectionManager) -> None:
        self.db_manager = db_manager

    def get_default_user(self) -> Optional[UserEntity]:
        with self.db_manager.connect() as conn:
            row = conn.execute(
                "SELECT * FROM users ORDER BY created_at ASC LIMIT 1"
            ).fetchone()
        if not row:
            return None
        return UserEntity(
            id=row["id"],
            name=row["name"],
            email=row["email"],
            timezone=row["timezone"],
            created_at=row["created_at"],
        )

    def upsert_user(self, user: UserEntity) -> UserEntity:
        with self.db_manager.connect() as conn:
            conn.execute(
                """
                INSERT INTO users (id, name, email, timezone, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    email = excluded.email,
                    timezone = excluded.timezone
                """,
                (user.id, user.name, user.email, user.timezone, user.created_at),
            )
        return user


class SQLiteIntegrationRepository(IntegrationRepository):
    """SQLite implementation of IntegrationRepository."""

    def __init__(self, db_manager: DatabaseConnectionManager) -> None:
        self.db_manager = db_manager

    def list_all(self) -> List[IntegrationEntity]:
        with self.db_manager.connect() as conn:
            rows = conn.execute("SELECT * FROM integrations ORDER BY provider ASC").fetchall()
        return [
            IntegrationEntity(
                id=row["id"],
                provider=row["provider"],
                connection_status=row["connection_status"],
                last_sync_at=row["last_sync_at"],
                credential_reference=row["credential_reference"],
            )
            for row in rows
        ]

    def get_by_provider(self, provider: str) -> Optional[IntegrationEntity]:
        with self.db_manager.connect() as conn:
            row = conn.execute(
                "SELECT * FROM integrations WHERE provider = ?", (provider,)
            ).fetchone()
        if not row:
            return None
        return IntegrationEntity(
            id=row["id"],
            provider=row["provider"],
            connection_status=row["connection_status"],
            last_sync_at=row["last_sync_at"],
            credential_reference=row["credential_reference"],
        )

    def upsert(self, integration: IntegrationEntity) -> IntegrationEntity:
        with self.db_manager.connect() as conn:
            conn.execute(
                """
                INSERT INTO integrations
                    (id, provider, connection_status, last_sync_at, credential_reference)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(provider) DO UPDATE SET
                    connection_status = excluded.connection_status,
                    last_sync_at = excluded.last_sync_at,
                    credential_reference = excluded.credential_reference
                """,
                (
                    integration.id,
                    integration.provider,
                    integration.connection_status,
                    integration.last_sync_at,
                    integration.credential_reference,
                ),
            )
        return integration


class SQLiteNotificationRepository(NotificationRepository):
    """SQLite implementation of NotificationRepository."""

    def __init__(self, db_manager: DatabaseConnectionManager) -> None:
        self.db_manager = db_manager

    def list_for_task(self, task_id: str) -> List[NotificationEntity]:
        with self.db_manager.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM notifications WHERE task_id = ? ORDER BY scheduled_at ASC",
                (task_id,),
            ).fetchall()
        return [
            NotificationEntity(
                id=row["id"],
                task_id=row["task_id"],
                scheduled_at=row["scheduled_at"],
                notification_type=row["notification_type"],
                delivery_status=row["delivery_status"],
            )
            for row in rows
        ]

    def create(self, notification: NotificationEntity) -> NotificationEntity:
        with self.db_manager.connect() as conn:
            conn.execute(
                """
                INSERT INTO notifications
                    (id, task_id, scheduled_at, notification_type, delivery_status)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    notification.id,
                    notification.task_id,
                    notification.scheduled_at,
                    notification.notification_type,
                    notification.delivery_status,
                ),
            )
        return notification

    def delete_for_task(self, task_id: str) -> int:
        with self.db_manager.connect() as conn:
            cursor = conn.execute(
                "DELETE FROM notifications WHERE task_id = ?", (task_id,)
            )
        return cursor.rowcount


class SQLiteProcessedSourceRepository(ProcessedSourceRepository):
    """SQLite implementation of ProcessedSourceRepository."""

    def __init__(self, db_manager: DatabaseConnectionManager) -> None:
        self.db_manager = db_manager

    def exists(self, provider: str, source_id: str) -> bool:
        with self.db_manager.connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM processed_sources WHERE provider = ? AND source_id = ?",
                (provider, source_id),
            ).fetchone()
        return row is not None

    def record(self, item: ProcessedSourceEntity) -> ProcessedSourceEntity:
        with self.db_manager.connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO processed_sources
                    (id, provider, source_id, processed_at, content_fingerprint)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    item.id,
                    item.provider,
                    item.source_id,
                    item.processed_at,
                    item.content_fingerprint,
                ),
            )
        return item


def _row_to_review(row: sqlite3.Row) -> ExtractionReviewEntity:
    return ExtractionReviewEntity(
        id=row["id"],
        title=row["title"],
        subject=row["subject"],
        description=row["description"],
        deadline=row["deadline"],
        category=TaskCategory(row["category"]),
        priority=TaskPriority(row["priority"]),
        source=TaskSource(row["source"]),
        source_reference=row["source_reference"],
        confidence=float(row["confidence"]),
        confidence_tier=row["confidence_tier"],
        ambiguity_notes=row["ambiguity_notes"],
        raw_excerpt=row["raw_excerpt"],
        review_status=row["review_status"],
        created_at=row["created_at"],
    )


class SQLiteExtractionReviewRepository(ExtractionReviewRepository):
    """SQLite implementation of ExtractionReviewRepository."""

    def __init__(self, db_manager: DatabaseConnectionManager) -> None:
        self.db_manager = db_manager

    def create(self, review: ExtractionReviewEntity) -> ExtractionReviewEntity:
        with self.db_manager.connect() as conn:
            conn.execute(
                """
                INSERT INTO extraction_reviews (
                    id, title, subject, description, deadline, category,
                    priority, source, source_reference, confidence,
                    confidence_tier, ambiguity_notes, raw_excerpt,
                    review_status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    review.id,
                    review.title,
                    review.subject,
                    review.description,
                    review.deadline,
                    review.category.value,
                    review.priority.value,
                    review.source.value,
                    review.source_reference,
                    review.confidence,
                    review.confidence_tier,
                    review.ambiguity_notes,
                    review.raw_excerpt,
                    review.review_status,
                    review.created_at,
                ),
            )
        return review

    def list_pending(self) -> List[ExtractionReviewEntity]:
        with self.db_manager.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM extraction_reviews
                WHERE review_status = 'pending'
                ORDER BY created_at DESC
                """
            ).fetchall()
        return [_row_to_review(row) for row in rows]

    def get_by_id(self, review_id: str) -> Optional[ExtractionReviewEntity]:
        with self.db_manager.connect() as conn:
            row = conn.execute(
                "SELECT * FROM extraction_reviews WHERE id = ?", (review_id,)
            ).fetchone()
        return _row_to_review(row) if row else None

    def update_status(self, review_id: str, review_status: str) -> bool:
        with self.db_manager.connect() as conn:
            cursor = conn.execute(
                "UPDATE extraction_reviews SET review_status = ? WHERE id = ?",
                (review_status, review_id),
            )
        return cursor.rowcount > 0

    def delete(self, review_id: str) -> bool:
        with self.db_manager.connect() as conn:
            cursor = conn.execute(
                "DELETE FROM extraction_reviews WHERE id = ?", (review_id,)
            )
        return cursor.rowcount > 0
