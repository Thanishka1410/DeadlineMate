"""Pydantic schemas for Gemini structured output, deterministic validation, and reviews."""

from typing import Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from app.models.task import TaskCategory, TaskPriority, TaskSource


class GeminiRawTask(BaseModel):
    """Schema enforced on raw structured JSON returned by Gemini or mock extractor."""

    title: str = Field(..., min_length=1, max_length=200)
    subject: str = Field(default="General", max_length=80)
    description: str = Field(default="", max_length=2000)
    category: str = Field(default="Other")
    deadline: Optional[str] = Field(
        default=None,
        description="ISO-8601 date or datetime ONLY when unambiguous; otherwise null.",
    )
    deadline_text: Optional[str] = Field(
        default=None,
        description="Exact date/time phrase from announcement if present.",
    )
    priority: str = Field(default="Medium")
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    is_casual_date_only: bool = Field(default=False)
    ambiguity_notes: Optional[str] = Field(default=None)


class GeminiRawExtractionPayload(BaseModel):
    """Top-level structured JSON response contract for Gemini."""

    tasks: List[GeminiRawTask] = Field(default_factory=list)


class ExtractionRequest(BaseModel):
    text: str = Field(..., min_length=3, max_length=20000)
    source: TaskSource = Field(default=TaskSource.AI_TEXT)
    source_reference: Optional[str] = Field(default=None, max_length=500)
    announcement_timestamp: Optional[str] = Field(default=None)
    timezone: str = Field(default="Asia/Kolkata")
    auto_save: bool = Field(default=True)

    @field_validator("text")
    @classmethod
    def ensure_non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Announcement text cannot be blank.")
        return value.strip()


class ExtractedTaskCandidate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    subject: str = Field(default="General")
    description: str = Field(default="")
    category: TaskCategory = Field(default=TaskCategory.OTHER)
    deadline: Optional[str] = Field(default=None)
    raw_deadline_text: Optional[str] = Field(default=None)
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM)
    raw_confidence: float = Field(..., ge=0.0, le=1.0)
    confidence: float = Field(..., ge=0.0, le=1.0)
    confidence_tier: str = Field(..., pattern="^(high|medium|low)$")
    action_taken: str = Field(
        ..., pattern="^(auto_saved|review_required|needs_deadline_input|preview_only)$"
    )
    saved_task_id: Optional[str] = Field(default=None)
    review_id: Optional[str] = Field(default=None)
    ambiguity_notes: Optional[str] = Field(default=None)


class ExtractionResponse(BaseModel):
    tasks: List[ExtractedTaskCandidate]
    auto_saved_count: int
    review_required_count: int
    needs_input_count: int
    model_used: str
    used_mock: bool
    processed_at: str
    thresholds: Dict[str, float]


class ExtractionReviewResponse(BaseModel):
    id: str
    title: str
    subject: str
    description: str
    deadline: Optional[str]
    category: TaskCategory
    priority: TaskPriority
    source: TaskSource
    source_reference: Optional[str]
    confidence: float
    confidence_tier: str
    ambiguity_notes: Optional[str]
    raw_excerpt: str
    review_status: str
    created_at: str


class ReviewConfirmRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    subject: Optional[str] = Field(default=None, min_length=1, max_length=80)
    description: Optional[str] = Field(default=None, max_length=4000)
    deadline: Optional[str] = Field(default=None)
    category: Optional[TaskCategory] = None
    priority: Optional[TaskPriority] = None
