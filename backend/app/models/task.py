"""Task domain models and enumerations."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class TaskCategory(str, Enum):
    ASSIGNMENT = "Assignment"
    EXAMINATION = "Examination"
    LAB_RECORD = "Lab Record"
    PROJECT = "Project"
    SEMINAR = "Seminar"
    PRESENTATION = "Presentation"
    FEE_PAYMENT = "Fee Payment"
    OTHER = "Other"


class TaskPriority(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class TaskStatus(str, Enum):
    NOT_STARTED = "Not Started"
    IN_PROGRESS = "In Progress"
    COMPLETED = "Completed"
    OVERDUE = "Overdue"


class TaskSource(str, Enum):
    MANUAL = "Manual"
    GMAIL = "Gmail"
    GOOGLE_CLASSROOM = "Google Classroom"
    WHATSAPP_SHARE = "WhatsApp Share"
    PDF = "PDF"
    IMAGE_OCR = "Image OCR"
    AI_TEXT = "AI Text"


@dataclass
class TaskEntity:
    """Internal persistence representation of an academic task."""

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


@dataclass
class ExtractionReviewEntity:
    """Medium/low-confidence extracted task awaiting user confirmation or deadline input."""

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
