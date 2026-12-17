"""Google Classroom OAuth 2.0 coursework synchronization service."""

from dataclasses import dataclass
from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

from app.config import Settings
from app.database.repository import IntegrationRepository, TaskRepository
from app.models.task import TaskCategory, TaskPriority, TaskSource, TaskStatus
from app.models.user import IntegrationEntity
from app.schemas.task_schema import TaskCreate, TaskUpdate
from app.services.duplicate_service import DuplicateService, normalize_subject
from app.services.task_service import TaskService
from app.utils.date_parser import utc_now_iso

logger = logging.getLogger(__name__)

CLASSROOM_SCOPES = [
    "https://www.googleapis.com/auth/classroom.courses.readonly",
    "https://www.googleapis.com/auth/classroom.coursework.me.readonly",
]


@dataclass
class ClassroomSyncSummary:
    provider: str
    used_mock: bool
    courses_scanned: int
    tasks_created: int
    tasks_updated: int
    duplicates_skipped: int
    uncertain_duplicates: List[Dict[str, Any]]
    synced_at: str


def _parse_classroom_due(work: Dict[str, Any]) -> Optional[str]:
    due_date = work.get("dueDate")
    if not due_date:
        return None
    due_time = work.get("dueTime") or {}
    dt = datetime(
        year=int(due_date["year"]),
        month=int(due_date["month"]),
        day=int(due_date["day"]),
        hour=int(due_time.get("hours", 23)),
        minute=int(due_time.get("minutes", 59)),
        tzinfo=timezone.utc,
    )
    return dt.isoformat()


def _infer_course_subject(course_name: str) -> str:
    lowered = course_name.lower()
    if "database" in lowered or "dbms" in lowered:
        return "DBMS"
    if "network" in lowered or "cn" in lowered:
        return "CN"
    if "operating" in lowered:
        return "OS"
    if "software" in lowered:
        return "SE"
    if "machine learning" in lowered:
        return "ML"
    if "artificial intelligence" in lowered:
        return "AI"
    return course_name[:40].strip() or "General"


class ClassroomService:
    """Syncs Google Classroom coursework into tasks with change tracking & deduplication."""

    def __init__(
        self,
        settings: Settings,
        integration_repo: IntegrationRepository,
        task_repo: TaskRepository,
        task_service: TaskService,
        duplicate_service: DuplicateService,
    ) -> None:
        self.settings = settings
        self.integration_repo = integration_repo
        self.task_repo = task_repo
        self.task_service = task_service
        self.duplicate_service = duplicate_service

    @property
    def token_path(self) -> Path:
        base_dir = self.settings.resolved_database_path.parent
        token_dir = base_dir / "tokens"
        token_dir.mkdir(parents=True, exist_ok=True)
        return token_dir / "classroom_oauth_token.json"

    @property
    def oauth_configured(self) -> bool:
        return bool(
            self.settings.google_oauth_client_id.strip()
            and self.settings.google_oauth_client_secret.strip()
        )

    def _client_config(self) -> Dict[str, Any]:
        return {
            "web": {
                "client_id": self.settings.google_oauth_client_id,
                "client_secret": self.settings.google_oauth_client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [self.settings.google_oauth_redirect_uri],
            }
        }

    def get_authorization_url(self) -> str:
        if not self.oauth_configured:
            raise ValueError("Google OAuth client credentials are not configured.")
        flow = Flow.from_client_config(
            self._client_config(),
            scopes=CLASSROOM_SCOPES,
            redirect_uri=self.settings.google_oauth_redirect_uri,
        )
        auth_url, _ = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )
        return auth_url

    def complete_oauth_callback(self, code: str) -> IntegrationEntity:
        if not self.oauth_configured:
            raise ValueError("Google OAuth client credentials are not configured.")
        flow = Flow.from_client_config(
            self._client_config(),
            scopes=CLASSROOM_SCOPES,
            redirect_uri=self.settings.google_oauth_redirect_uri,
        )
        flow.fetch_token(code=code)
        self.token_path.write_text(flow.credentials.to_json(), encoding="utf-8")
        return self.integration_repo.upsert(
            IntegrationEntity(
                id="int-classroom",
                provider="google_classroom",
                connection_status="connected",
                last_sync_at=None,
                credential_reference=str(self.token_path),
            )
        )

    def disconnect(self) -> IntegrationEntity:
        if self.token_path.exists():
            self.token_path.unlink()
        return self.integration_repo.upsert(
            IntegrationEntity(
                id="int-classroom",
                provider="google_classroom",
                connection_status="disconnected",
                last_sync_at=None,
                credential_reference=None,
            )
        )

    def _load_credentials(self) -> Optional[Credentials]:
        if not self.token_path.exists():
            return None
        creds = Credentials.from_authorized_user_file(
            str(self.token_path), CLASSROOM_SCOPES
        )
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(GoogleAuthRequest())
            self.token_path.write_text(creds.to_json(), encoding="utf-8")
        return creds if creds and creds.valid else None

    def _fetch_live_coursework(self) -> tuple[int, List[Dict[str, Any]]]:
        creds = self._load_credentials()
        if not creds:
            raise ValueError("Google Classroom OAuth token missing or invalid.")
        service = build("classroom", "v1", credentials=creds, cache_discovery=False)
        courses_resp = service.courses().list(courseStates=["ACTIVE"]).execute()
        courses = courses_resp.get("courses") or []
        items: List[Dict[str, Any]] = []
        for course in courses:
            course_id = course["id"]
            course_name = course.get("name", "General")
            cw_resp = (
                service.courses()
                .courseWork()
                .list(courseId=course_id, courseWorkStates=["PUBLISHED"])
                .execute()
            )
            for work in cw_resp.get("courseWork") or []:
                items.append(
                    {
                        "course_id": course_id,
                        "course_name": course_name,
                        "work": work,
                    }
                )
        return len(courses), items

    @staticmethod
    def _mock_coursework() -> tuple[int, List[Dict[str, Any]]]:
        return 2, [
            {
                "course_id": "mock-cs301",
                "course_name": "Database Management Systems",
                "work": {
                    "id": "cw-dbms-3",
                    "title": "DBMS Assignment 3",
                    "description": "Implement B+ Tree index insertion in SQLite/Python.",
                    "dueDate": {"year": 2026, "month": 12, "day": 22},
                    "dueTime": {"hours": 18, "minutes": 29},
                },
            },
            {
                "course_id": "mock-cs302",
                "course_name": "Operating Systems",
                "work": {
                    "id": "cw-os-project-1",
                    "title": "OS Process Scheduler Simulation",
                    "description": "Submit Round-Robin and MLFQ scheduler report.",
                    "dueDate": {"year": 2026, "month": 12, "day": 26},
                    "dueTime": {"hours": 18, "minutes": 29},
                },
            },
        ]

    def sync_coursework(self, use_mock: Optional[bool] = None) -> ClassroomSyncSummary:
        creds = self._load_credentials() if (use_mock is not True and self.oauth_configured) else None
        running_mock = use_mock is True or creds is None

        if running_mock:
            courses_count, items = self._mock_coursework()
        else:
            courses_count, items = self._fetch_live_coursework()

        created = 0
        updated = 0
        duplicates_skipped = 0
        uncertain_duplicates: List[Dict[str, Any]] = []

        existing_tasks = self.task_repo.list_all()
        by_source_ref = {
            t.source_reference: t for t in existing_tasks if t.source_reference
        }

        for entry in items:
            course_id = entry["course_id"]
            subject = _infer_course_subject(entry["course_name"])
            work = entry["work"]
            work_id = work["id"]
            source_ref = f"classroom://{course_id}/{work_id}"
            title = (work.get("title") or "Classroom Assignment").strip()
            description = (work.get("description") or "").strip()
            deadline = _parse_classroom_due(work)

            # 1. Existing Classroom task -> update only if changed
            if source_ref in by_source_ref:
                existing = by_source_ref[source_ref]
                if (
                    existing.title != title
                    or existing.deadline != deadline
                    or existing.description != description
                ):
                    self.task_service.update_task(
                        existing.id,
                        TaskUpdate(
                            title=title,
                            description=description,
                            deadline=deadline,
                            clear_deadline=(deadline is None),
                        ),
                    )
                    updated += 1
                continue

            # 2. Cross-source duplicate detection (e.g., same assignment from Gmail)
            dup = self.duplicate_service.evaluate_candidate(
                title=title,
                subject=subject,
                deadline=deadline,
                source_reference=source_ref,
            )
            if dup.match_type == "exact_duplicate":
                duplicates_skipped += 1
                continue
            if dup.match_type == "uncertain_match" and dup.matched_task is not None:
                uncertain_duplicates.append(
                    {
                        "candidate_title": title,
                        "existing_task_id": dup.matched_task.id,
                        "existing_title": dup.matched_task.title,
                        "similarity_score": dup.similarity_score,
                        "reason": dup.reason,
                    }
                )

            self.task_service.create_task(
                TaskCreate(
                    title=title,
                    subject=subject,
                    description=description,
                    deadline=deadline,
                    category=TaskCategory.ASSIGNMENT,
                    priority=TaskPriority.HIGH if deadline else TaskPriority.MEDIUM,
                    status=TaskStatus.NOT_STARTED,
                    source=TaskSource.GOOGLE_CLASSROOM,
                    source_reference=source_ref,
                    confidence=0.98,
                )
            )
            created += 1

        synced_at = utc_now_iso()
        self.integration_repo.upsert(
            IntegrationEntity(
                id="int-classroom",
                provider="google_classroom",
                connection_status="mock_connected" if running_mock else "connected",
                last_sync_at=synced_at,
                credential_reference=(
                    "mock://classroom/dev-sandbox" if running_mock else str(self.token_path)
                ),
            )
        )

        return ClassroomSyncSummary(
            provider="google_classroom",
            used_mock=running_mock,
            courses_scanned=courses_count,
            tasks_created=created,
            tasks_updated=updated,
            duplicates_skipped=duplicates_skipped,
            uncertain_duplicates=uncertain_duplicates,
            synced_at=synced_at,
        )
