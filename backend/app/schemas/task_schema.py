"""Pydantic schemas for tasks, dashboard analytics, users, and integrations."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

from app.models.task import TaskCategory, TaskPriority, TaskSource, TaskStatus
from app.utils.date_parser import parse_iso_datetime
from app.utils.validators import normalize_text


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    subject: str = Field(default="General", min_length=1, max_length=80)
    description: str = Field(default="", max_length=4000)
    deadline: Optional[str] = Field(
        default=None,
        description="ISO-8601 deadline timestamp or date string (nullable when ambiguous).",
    )
    category: TaskCategory = Field(default=TaskCategory.OTHER)
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM)
    status: TaskStatus = Field(default=TaskStatus.NOT_STARTED)
    source: TaskSource = Field(default=TaskSource.MANUAL)
    source_reference: Optional[str] = Field(default=None, max_length=500)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    @field_validator("title", "subject")
    @classmethod
    def clean_short_text(cls, value: str) -> str:
        cleaned = normalize_text(value)
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned

    @field_validator("deadline")
    @classmethod
    def validate_deadline(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not value.strip():
            return None
        parsed = parse_iso_datetime(value)
        return parsed.isoformat() if parsed else None


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    subject: Optional[str] = Field(default=None, min_length=1, max_length=80)
    description: Optional[str] = Field(default=None, max_length=4000)
    deadline: Optional[str] = Field(default=None)
    clear_deadline: bool = Field(default=False)
    category: Optional[TaskCategory] = None
    priority: Optional[TaskPriority] = None
    status: Optional[TaskStatus] = None
    source: Optional[TaskSource] = None
    source_reference: Optional[str] = Field(default=None, max_length=500)
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)

    @field_validator("title", "subject")
    @classmethod
    def clean_optional_text(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = normalize_text(value)
        if not cleaned:
            raise ValueError("Field must not be blank.")
        return cleaned

    @field_validator("deadline")
    @classmethod
    def validate_deadline(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not value.strip():
            return None
        parsed = parse_iso_datetime(value)
        return parsed.isoformat() if parsed else None


class TaskResponse(BaseModel):
    id: str
    title: str
    subject: str
    description: str
    deadline: Optional[str]
    category: TaskCategory
    priority: TaskPriority
    status: TaskStatus
    source: TaskSource
    source_reference: Optional[str]
    confidence: float
    created_at: str
    updated_at: str


class TaskListResponse(BaseModel):
    total: int
    tasks: List[TaskResponse]


class DailyProductivityPoint(BaseModel):
    date: str
    label: str
    due_count: int
    completed_count: int


class DashboardSummaryResponse(BaseModel):
    greeting: str
    current_date: str
    timezone: str
    pending_count: int
    due_today_count: int
    due_tomorrow_count: int
    upcoming_count: int
    overdue_count: int
    completed_count: int
    weekly_productivity: List[DailyProductivityPoint]
    urgent_tasks: List[TaskResponse]
    recent_detected_tasks: List[TaskResponse]


class UserProfileSchema(BaseModel):
    id: str
    name: str
    email: str
    timezone: str
    created_at: str


class UserProfileUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    email: Optional[str] = Field(default=None, min_length=3, max_length=180)
    timezone: Optional[str] = Field(default=None, min_length=2, max_length=64)


class IntegrationStatusResponse(BaseModel):
    id: str
    provider: str
    connection_status: str
    last_sync_at: Optional[str]
    is_mock: bool = False
