"""Smart notification scheduling, rescheduling, cancellation, and timezone sync."""

from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from typing import List, Optional
import uuid

from app.database.repository import NotificationRepository, TaskRepository, UserRepository
from app.models.task import TaskEntity, TaskStatus
from app.models.user import NotificationEntity
from app.utils.date_parser import get_zoneinfo, parse_iso_datetime, utc_now


@dataclass
class NotificationPreferences:
    three_days_before: bool = True
    one_day_before: bool = True
    deadline_day: bool = True
    overdue: bool = True
    custom_days_before: Optional[int] = None
    deadline_day_hour: int = 9


class NotificationService:
    """Deterministic notification planner backed by SQLite."""

    def __init__(
        self,
        task_repo: TaskRepository,
        notification_repo: NotificationRepository,
        user_repo: UserRepository,
        default_timezone: str = "Asia/Kolkata",
    ) -> None:
        self.task_repo = task_repo
        self.notification_repo = notification_repo
        self.user_repo = user_repo
        self.default_timezone = default_timezone

    def _resolve_timezone(self) -> str:
        user = self.user_repo.get_default_user()
        return user.timezone if user else self.default_timezone

    def cancel_for_task(self, task_id: str) -> int:
        return self.notification_repo.delete_for_task(task_id)

    def sync_for_task(
        self,
        task: TaskEntity,
        prefs: Optional[NotificationPreferences] = None,
        reference_time: Optional[datetime] = None,
    ) -> List[NotificationEntity]:
        """Replace scheduled reminders for a task without duplicates."""
        self.notification_repo.delete_for_task(task.id)

        if task.status == TaskStatus.COMPLETED or not task.deadline:
            return []

        deadline_utc = parse_iso_datetime(task.deadline)
        if deadline_utc is None:
            return []

        cfg = prefs or NotificationPreferences()
        now = reference_time or utc_now()
        tz = get_zoneinfo(self._resolve_timezone())
        local_deadline = deadline_utc.astimezone(tz)

        candidates: List[tuple[str, datetime]] = []

        if cfg.three_days_before:
            candidates.append(("three_days_before", deadline_utc - timedelta(days=3)))
        if cfg.one_day_before:
            candidates.append(("one_day_before", deadline_utc - timedelta(days=1)))
        if cfg.custom_days_before and cfg.custom_days_before > 0:
            candidates.append(
                (
                    f"custom_{cfg.custom_days_before}_days_before",
                    deadline_utc - timedelta(days=cfg.custom_days_before),
                )
            )
        if cfg.deadline_day:
            morning_local = datetime.combine(
                local_deadline.date(),
                time(cfg.deadline_day_hour, 0, 0),
                tzinfo=tz,
            )
            morning_utc = morning_local.astimezone(timezone.utc)
            if morning_utc <= deadline_utc:
                candidates.append(("deadline_day", morning_utc))
        if cfg.overdue:
            overdue_at = max(deadline_utc + timedelta(hours=1), now + timedelta(minutes=5)) if deadline_utc < now else deadline_utc + timedelta(hours=1)
            candidates.append(("overdue", overdue_at))

        created: List[NotificationEntity] = []
        seen_types = set()
        for ntype, sched_dt in candidates:
            if ntype in seen_types:
                continue
            # Skip future-only reminders that are already in the past (except overdue)
            if ntype != "overdue" and sched_dt <= now:
                continue
            seen_types.add(ntype)
            entity = NotificationEntity(
                id=str(uuid.uuid4()),
                task_id=task.id,
                scheduled_at=sched_dt.isoformat(),
                notification_type=ntype,
                delivery_status="pending",
            )
            self.notification_repo.create(entity)
            created.append(entity)

        return created

    def sync_all_tasks(
        self,
        prefs: Optional[NotificationPreferences] = None,
        reference_time: Optional[datetime] = None,
    ) -> int:
        """Recalculate notification schedules for all tasks (e.g., on timezone change)."""
        total = 0
        for task in self.task_repo.list_all():
            items = self.sync_for_task(task, prefs=prefs, reference_time=reference_time)
            total += len(items)
        return total

    def list_for_task(self, task_id: str) -> List[NotificationEntity]:
        return self.notification_repo.list_for_task(task_id)
