"""Core task management, overdue detection, and dashboard aggregation service."""

from datetime import datetime, timedelta, timezone
import logging
from typing import Dict, List, Optional
import uuid

from app.database.repository import TaskRepository, UserRepository
from app.models.task import (
    TaskCategory,
    TaskEntity,
    TaskPriority,
    TaskSource,
    TaskStatus,
)
from app.schemas.task_schema import (
    DailyProductivityPoint,
    DashboardSummaryResponse,
    TaskCreate,
    TaskResponse,
    TaskUpdate,
)
from app.utils.date_parser import get_zoneinfo, parse_iso_datetime, utc_now, utc_now_iso

logger = logging.getLogger(__name__)


def _entity_to_response(entity: TaskEntity) -> TaskResponse:
    return TaskResponse(
        id=entity.id,
        title=entity.title,
        subject=entity.subject,
        description=entity.description,
        deadline=entity.deadline,
        category=entity.category,
        priority=entity.priority,
        status=entity.status,
        source=entity.source,
        source_reference=entity.source_reference,
        confidence=entity.confidence,
        created_at=entity.created_at,
        updated_at=entity.updated_at,
    )


class TaskService:
    """Encapsulates business rules for tasks and dashboard analytics."""

    def __init__(
        self,
        task_repo: TaskRepository,
        user_repo: UserRepository,
        default_timezone: str = "Asia/Kolkata",
    ) -> None:
        self.task_repo = task_repo
        self.user_repo = user_repo
        self.default_timezone = default_timezone

    def sync_overdue_tasks(self, reference_time: Optional[datetime] = None) -> int:
        """Mark past-due non-completed tasks as Overdue."""
        now = reference_time or utc_now()
        updated = self.task_repo.mark_overdue_before(
            cutoff_iso=now.isoformat(),
            updated_at_iso=now.isoformat(),
        )
        if updated:
            logger.info("Marked %d task(s) as Overdue.", updated)
        return updated

    def create_task(self, payload: TaskCreate) -> TaskResponse:
        now = utc_now()
        now_iso = now.isoformat()
        status = payload.status
        deadline_dt = parse_iso_datetime(payload.deadline)
        if (
            deadline_dt is not None
            and deadline_dt < now
            and status in (TaskStatus.NOT_STARTED, TaskStatus.IN_PROGRESS)
        ):
            status = TaskStatus.OVERDUE

        entity = TaskEntity(
            id=str(uuid.uuid4()),
            title=payload.title,
            subject=payload.subject,
            description=payload.description,
            deadline=payload.deadline,
            category=payload.category,
            priority=payload.priority,
            status=status,
            source=payload.source,
            source_reference=payload.source_reference,
            confidence=payload.confidence,
            created_at=now_iso,
            updated_at=now_iso,
        )
        created = self.task_repo.create(entity)
        return _entity_to_response(created)

    def get_task(self, task_id: str) -> Optional[TaskResponse]:
        self.sync_overdue_tasks()
        entity = self.task_repo.get_by_id(task_id)
        return _entity_to_response(entity) if entity else None

    def list_tasks(
        self,
        status: Optional[TaskStatus] = None,
        category: Optional[TaskCategory] = None,
        priority: Optional[TaskPriority] = None,
        subject: Optional[str] = None,
        source: Optional[TaskSource] = None,
        search: Optional[str] = None,
    ) -> List[TaskResponse]:
        self.sync_overdue_tasks()
        entities = self.task_repo.list_all(
            status=status,
            category=category,
            priority=priority,
            subject=subject,
            source=source,
            search=search,
        )
        return [_entity_to_response(item) for item in entities]

    def update_task(self, task_id: str, payload: TaskUpdate) -> Optional[TaskResponse]:
        existing = self.task_repo.get_by_id(task_id)
        if not existing:
            return None

        now = utc_now()
        new_deadline = None if payload.clear_deadline else (
            payload.deadline if payload.deadline is not None else existing.deadline
        )
        new_status = payload.status if payload.status is not None else existing.status

        deadline_dt = parse_iso_datetime(new_deadline)
        if new_status != TaskStatus.COMPLETED and deadline_dt is not None:
            if deadline_dt < now and new_status in (
                TaskStatus.NOT_STARTED,
                TaskStatus.IN_PROGRESS,
            ):
                new_status = TaskStatus.OVERDUE
            elif deadline_dt >= now and new_status == TaskStatus.OVERDUE:
                new_status = TaskStatus.NOT_STARTED

        updated_entity = TaskEntity(
            id=existing.id,
            title=payload.title if payload.title is not None else existing.title,
            subject=payload.subject if payload.subject is not None else existing.subject,
            description=(
                payload.description if payload.description is not None else existing.description
            ),
            deadline=new_deadline,
            category=payload.category if payload.category is not None else existing.category,
            priority=payload.priority if payload.priority is not None else existing.priority,
            status=new_status,
            source=payload.source if payload.source is not None else existing.source,
            source_reference=(
                payload.source_reference
                if payload.source_reference is not None
                else existing.source_reference
            ),
            confidence=(
                payload.confidence if payload.confidence is not None else existing.confidence
            ),
            created_at=existing.created_at,
            updated_at=now.isoformat(),
        )
        saved = self.task_repo.update(updated_entity)
        return _entity_to_response(saved)

    def complete_task(self, task_id: str) -> Optional[TaskResponse]:
        return self.update_task(task_id, TaskUpdate(status=TaskStatus.COMPLETED))

    def delete_task(self, task_id: str) -> bool:
        return self.task_repo.delete(task_id)

    def get_dashboard_summary(
        self, reference_time: Optional[datetime] = None
    ) -> DashboardSummaryResponse:
        now_utc = reference_time or utc_now()
        self.sync_overdue_tasks(reference_time=now_utc)

        user = self.user_repo.get_default_user()
        tz_name = user.timezone if user else self.default_timezone
        tz = get_zoneinfo(tz_name)
        now_local = now_utc.astimezone(tz)
        today_local = now_local.date()
        tomorrow_local = today_local + timedelta(days=1)

        hour = now_local.hour
        if hour < 12:
            greeting = "Good morning"
        elif hour < 17:
            greeting = "Good afternoon"
        else:
            greeting = "Good evening"
        if user and user.name and user.name != "Student":
            greeting = f"{greeting}, {user.name}"

        all_tasks = self.task_repo.list_all()

        pending_count = 0
        due_today_count = 0
        due_tomorrow_count = 0
        upcoming_count = 0
        overdue_count = 0
        completed_count = 0
        urgent_candidates: List[TaskEntity] = []

        for task in all_tasks:
            if task.status == TaskStatus.COMPLETED:
                completed_count += 1
                continue

            pending_count += 1
            if task.status == TaskStatus.OVERDUE:
                overdue_count += 1
                urgent_candidates.append(task)
                continue

            deadline_dt = parse_iso_datetime(task.deadline)
            if deadline_dt is None:
                continue

            local_deadline_date = deadline_dt.astimezone(tz).date()
            if local_deadline_date == today_local:
                due_today_count += 1
                urgent_candidates.append(task)
            elif local_deadline_date == tomorrow_local:
                due_tomorrow_count += 1
                urgent_candidates.append(task)
            elif local_deadline_date > tomorrow_local:
                upcoming_count += 1
                if local_deadline_date <= today_local + timedelta(days=7):
                    urgent_candidates.append(task)

        # Weekly productivity overview: 7-day window starting 6 days ago through today
        week_dates = [today_local - timedelta(days=offset) for offset in range(6, -1, -1)]
        due_by_day: Dict[str, int] = {d.isoformat(): 0 for d in week_dates}
        completed_by_day: Dict[str, int] = {d.isoformat(): 0 for d in week_dates}

        for task in all_tasks:
            deadline_dt = parse_iso_datetime(task.deadline)
            if deadline_dt is not None:
                d_key = deadline_dt.astimezone(tz).date().isoformat()
                if d_key in due_by_day:
                    due_by_day[d_key] += 1
            if task.status == TaskStatus.COMPLETED:
                updated_dt = parse_iso_datetime(task.updated_at)
                if updated_dt is not None:
                    u_key = updated_dt.astimezone(tz).date().isoformat()
                    if u_key in completed_by_day:
                        completed_by_day[u_key] += 1

        weekly_productivity = [
            DailyProductivityPoint(
                date=d.isoformat(),
                label=d.strftime("%a"),
                due_count=due_by_day[d.isoformat()],
                completed_count=completed_by_day[d.isoformat()],
            )
            for d in week_dates
        ]

        # Prioritize overdue first, then earliest deadline
        urgent_candidates.sort(
            key=lambda t: (
                0 if t.status == TaskStatus.OVERDUE else 1,
                t.deadline or "9999-12-31T23:59:59+00:00",
            )
        )

        recent_detected = sorted(
            all_tasks,
            key=lambda t: t.created_at,
            reverse=True,
        )[:5]

        return DashboardSummaryResponse(
            greeting=greeting,
            current_date=now_local.strftime("%A, %b %d, %Y"),
            timezone=tz_name,
            pending_count=pending_count,
            due_today_count=due_today_count,
            due_tomorrow_count=due_tomorrow_count,
            upcoming_count=upcoming_count,
            overdue_count=overdue_count,
            completed_count=completed_count,
            weekly_productivity=weekly_productivity,
            urgent_tasks=[_entity_to_response(t) for t in urgent_candidates[:6]],
            recent_detected_tasks=[_entity_to_response(t) for t in recent_detected],
        )

    def seed_demo_tasks_if_empty(self) -> int:
        """Populate realistic mock academic tasks only when the database has zero tasks."""
        if self.task_repo.count() > 0:
            return 0

        now = utc_now()
        samples = [
            TaskCreate(
                title="DBMS Normalization & ER Diagram Assignment",
                subject="DBMS",
                description="Submit normalized relational schema (up to BCNF) and ER diagram PDF.",
                deadline=(now + timedelta(hours=5)).isoformat(),
                category=TaskCategory.ASSIGNMENT,
                priority=TaskPriority.HIGH,
                status=TaskStatus.IN_PROGRESS,
                source=TaskSource.GOOGLE_CLASSROOM,
                source_reference="mock://classroom/cs301/assign-4",
                confidence=0.96,
            ),
            TaskCreate(
                title="Computer Networks Socket Lab Record",
                subject="CN",
                description="Complete TCP/UDP client-server experiment observations and output screenshots.",
                deadline=(now + timedelta(days=1, hours=4)).isoformat(),
                category=TaskCategory.LAB_RECORD,
                priority=TaskPriority.HIGH,
                status=TaskStatus.NOT_STARTED,
                source=TaskSource.GMAIL,
                source_reference="mock://gmail/msg-cn-lab-07",
                confidence=0.91,
            ),
            TaskCreate(
                title="Operating Systems Mid-Semester Examination",
                subject="OS",
                description="Syllabus: CPU scheduling, synchronization, deadlocks, and virtual memory.",
                deadline=(now + timedelta(days=3)).isoformat(),
                category=TaskCategory.EXAMINATION,
                priority=TaskPriority.HIGH,
                status=TaskStatus.NOT_STARTED,
                source=TaskSource.PDF,
                source_reference="mock://pdf/exam-timetable-sem5.pdf",
                confidence=0.94,
            ),
            TaskCreate(
                title="AI Mini-Project Phase 1 Review Presentation",
                subject="AI & ML",
                description="Prepare 8-slide deck covering problem statement, dataset, and baseline metrics.",
                deadline=(now + timedelta(days=5)).isoformat(),
                category=TaskCategory.PRESENTATION,
                priority=TaskPriority.MEDIUM,
                status=TaskStatus.NOT_STARTED,
                source=TaskSource.WHATSAPP_SHARE,
                source_reference="mock://whatsapp/class-group-notice",
                confidence=0.78,
            ),
            TaskCreate(
                title="Even Semester Tuition & Lab Fee Payment",
                subject="Administration",
                description="Pay semester registration fee on the student portal before late fine applies.",
                deadline=(now - timedelta(days=1)).isoformat(),
                category=TaskCategory.FEE_PAYMENT,
                priority=TaskPriority.HIGH,
                status=TaskStatus.NOT_STARTED,
                source=TaskSource.GMAIL,
                source_reference="mock://gmail/accounts-fee-reminder",
                confidence=0.89,
            ),
            TaskCreate(
                title="Software Engineering UML Use-Case Draft",
                subject="SE",
                description="Initial draft submitted and verified.",
                deadline=(now - timedelta(days=2)).isoformat(),
                category=TaskCategory.ASSIGNMENT,
                priority=TaskPriority.LOW,
                status=TaskStatus.COMPLETED,
                source=TaskSource.MANUAL,
                source_reference=None,
                confidence=1.0,
            ),
        ]
        for sample in samples:
            self.create_task(sample)
        return len(samples)
