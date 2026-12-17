"""AI deadline extraction orchestration, deterministic validation, and confidence gating."""

from datetime import datetime
import logging
from typing import List, Optional
import uuid

from app.config import Settings
from app.database.repository import ExtractionReviewRepository
from app.models.task import (
    ExtractionReviewEntity,
    TaskCategory,
    TaskPriority,
    TaskSource,
    TaskStatus,
)
from app.schemas.extraction_schema import (
    ExtractedTaskCandidate,
    ExtractionRequest,
    ExtractionResponse,
    ExtractionReviewResponse,
    GeminiRawTask,
    ReviewConfirmRequest,
)
from app.schemas.task_schema import TaskCreate, TaskResponse
from app.services.gemini_service import GeminiService
from app.services.task_service import TaskService
from app.utils.date_parser import (
    parse_iso_datetime,
    resolve_contextual_deadline,
    utc_now,
    utc_now_iso,
)
from app.utils.validators import normalize_text

logger = logging.getLogger(__name__)

_CATEGORY_MAP = {c.value.lower(): c for c in TaskCategory}
_PRIORITY_MAP = {p.value.lower(): p for p in TaskPriority}
_GENERIC_TITLES = {"task", "reminder", "update", "assignment", "deadline", "work", "notice"}


def _review_to_response(entity: ExtractionReviewEntity) -> ExtractionReviewResponse:
    return ExtractionReviewResponse(
        id=entity.id,
        title=entity.title,
        subject=entity.subject,
        description=entity.description,
        deadline=entity.deadline,
        category=entity.category,
        priority=entity.priority,
        source=entity.source,
        source_reference=entity.source_reference,
        confidence=entity.confidence,
        confidence_tier=entity.confidence_tier,
        ambiguity_notes=entity.ambiguity_notes,
        raw_excerpt=entity.raw_excerpt,
        review_status=entity.review_status,
        created_at=entity.created_at,
    )


class ExtractionService:
    """Validates AI-extracted candidates deterministically and routes by confidence tier."""

    def __init__(
        self,
        settings: Settings,
        gemini_service: GeminiService,
        task_service: TaskService,
        review_repo: ExtractionReviewRepository,
    ) -> None:
        self.settings = settings
        self.gemini_service = gemini_service
        self.task_service = task_service
        self.review_repo = review_repo

    def _normalize_category(self, raw_category: str) -> tuple[TaskCategory, bool]:
        matched = _CATEGORY_MAP.get(raw_category.strip().lower())
        if matched:
            return matched, True
        return TaskCategory.OTHER, False

    def _normalize_priority(self, raw_priority: str) -> TaskPriority:
        return _PRIORITY_MAP.get(raw_priority.strip().lower(), TaskPriority.MEDIUM)

    def _determine_tier(self, confidence: float) -> str:
        if confidence >= self.settings.high_confidence_threshold:
            return "high"
        if confidence >= self.settings.medium_confidence_threshold:
            return "medium"
        return "low"

    def validate_and_calibrate(
        self,
        raw: GeminiRawTask,
        reference_time: datetime,
        tz_name: str,
    ) -> dict:
        """Apply deterministic rules so we never blindly trust LLM confidence."""
        title = normalize_text(raw.title)
        subject = normalize_text(raw.subject) or "General"
        category, known_category = self._normalize_category(raw.category)
        priority = self._normalize_priority(raw.priority)

        notes: List[str] = []
        if raw.ambiguity_notes:
            notes.append(raw.ambiguity_notes)

        calibrated = float(raw.confidence)

        # Resolve deadline deterministically using either deadline_text or deadline ISO
        deadline_iso: Optional[str] = None
        if raw.deadline_text:
            resolved_phrase = resolve_contextual_deadline(
                raw.deadline_text, reference_time=reference_time, tz_name=tz_name
            )
            if resolved_phrase.is_ambiguous:
                deadline_iso = None
                calibrated = min(calibrated, 0.50)
                if resolved_phrase.reason:
                    notes.append(resolved_phrase.reason)
            elif resolved_phrase.iso_utc:
                deadline_iso = resolved_phrase.iso_utc
        if deadline_iso is None and raw.deadline and not (
            raw.deadline_text
            and resolve_contextual_deadline(
                raw.deadline_text, reference_time=reference_time, tz_name=tz_name
            ).is_ambiguous
        ):
            resolved_iso = resolve_contextual_deadline(
                raw.deadline, reference_time=reference_time, tz_name=tz_name
            )
            if resolved_iso.iso_utc and not resolved_iso.is_ambiguous:
                deadline_iso = resolved_iso.iso_utc
            else:
                calibrated = min(calibrated, 0.50)
                notes.append("Unparseable deadline returned by model; cleared to null.")

        # Rule 1: Missing deadline -> strictly cap into low confidence, never invent one
        if deadline_iso is None:
            calibrated = min(calibrated, 0.50)
            if not notes:
                notes.append("No unambiguous deadline found; user input required.")

        # Rule 2: Past deadline relative to announcement timestamp -> likely casual/historical date
        else:
            parsed_dl = parse_iso_datetime(deadline_iso)
            if parsed_dl is not None and parsed_dl < reference_time:
                calibrated = min(calibrated - 0.35, 0.65)
                notes.append(
                    "Detected deadline precedes announcement timestamp; verify if casual mention."
                )

        # Rule 3: Weak/generic title signal -> prevent silent auto-save
        if len(title) < 4 or title.lower() in _GENERIC_TITLES:
            calibrated = min(calibrated - 0.25, 0.70)
            notes.append("Task title is generic; please review before saving.")

        # Rule 4: Unknown category minor penalty
        if not known_category:
            calibrated = max(0.0, calibrated - 0.05)

        calibrated = round(max(0.0, min(1.0, calibrated)), 3)
        tier = self._determine_tier(calibrated)

        # Extra safety invariant: high tier MUST have a non-null deadline
        if tier == "high" and deadline_iso is None:
            tier = "low"

        return {
            "title": title,
            "subject": subject,
            "description": normalize_text(raw.description),
            "category": category,
            "priority": priority,
            "deadline": deadline_iso,
            "raw_deadline_text": raw.deadline_text,
            "raw_confidence": round(float(raw.confidence), 3),
            "confidence": calibrated,
            "confidence_tier": tier,
            "ambiguity_notes": " ".join(dict.fromkeys(notes)) if notes else None,
        }

    def extract_and_process(self, payload: ExtractionRequest) -> ExtractionResponse:
        ref_time = parse_iso_datetime(payload.announcement_timestamp) or utc_now()
        raw_payload, model_used, used_mock = self.gemini_service.extract_raw_tasks(
            announcement_text=payload.text,
            reference_time=ref_time,
            tz_name=payload.timezone,
        )

        candidates: List[ExtractedTaskCandidate] = []
        auto_saved_count = 0
        review_required_count = 0
        needs_input_count = 0
        now_iso = utc_now_iso()

        for raw_task in raw_payload.tasks:
            if raw_task.is_casual_date_only:
                continue

            validated = self.validate_and_calibrate(
                raw_task, reference_time=ref_time, tz_name=payload.timezone
            )
            tier = validated["confidence_tier"]
            saved_task_id: Optional[str] = None
            review_id: Optional[str] = None

            if not payload.auto_save:
                action_taken = "preview_only"
            elif tier == "high":
                created = self.task_service.create_task(
                    TaskCreate(
                        title=validated["title"],
                        subject=validated["subject"],
                        description=validated["description"],
                        deadline=validated["deadline"],
                        category=validated["category"],
                        priority=validated["priority"],
                        status=TaskStatus.NOT_STARTED,
                        source=payload.source,
                        source_reference=payload.source_reference,
                        confidence=validated["confidence"],
                    )
                )
                saved_task_id = created.id
                action_taken = "auto_saved"
                auto_saved_count += 1
            else:
                review_entity = ExtractionReviewEntity(
                    id=str(uuid.uuid4()),
                    title=validated["title"],
                    subject=validated["subject"],
                    description=validated["description"],
                    deadline=validated["deadline"],
                    category=validated["category"],
                    priority=validated["priority"],
                    source=payload.source,
                    source_reference=payload.source_reference,
                    confidence=validated["confidence"],
                    confidence_tier=tier,
                    ambiguity_notes=validated["ambiguity_notes"],
                    raw_excerpt=payload.text[:500],
                    review_status="pending",
                    created_at=now_iso,
                )
                self.review_repo.create(review_entity)
                review_id = review_entity.id
                if tier == "medium":
                    action_taken = "review_required"
                    review_required_count += 1
                else:
                    action_taken = "needs_deadline_input"
                    needs_input_count += 1

            candidates.append(
                ExtractedTaskCandidate(
                    title=validated["title"],
                    subject=validated["subject"],
                    description=validated["description"],
                    category=validated["category"],
                    deadline=validated["deadline"],
                    raw_deadline_text=validated["raw_deadline_text"],
                    priority=validated["priority"],
                    raw_confidence=validated["raw_confidence"],
                    confidence=validated["confidence"],
                    confidence_tier=tier,
                    action_taken=action_taken,
                    saved_task_id=saved_task_id,
                    review_id=review_id,
                    ambiguity_notes=validated["ambiguity_notes"],
                )
            )

        return ExtractionResponse(
            tasks=candidates,
            auto_saved_count=auto_saved_count,
            review_required_count=review_required_count,
            needs_input_count=needs_input_count,
            model_used=model_used,
            used_mock=used_mock,
            processed_at=now_iso,
            thresholds={
                "high": self.settings.high_confidence_threshold,
                "medium": self.settings.medium_confidence_threshold,
            },
        )

    def list_pending_reviews(self) -> List[ExtractionReviewResponse]:
        return [_review_to_response(item) for item in self.review_repo.list_pending()]

    def confirm_review(
        self, review_id: str, edits: ReviewConfirmRequest
    ) -> Optional[TaskResponse]:
        review = self.review_repo.get_by_id(review_id)
        if not review or review.review_status != "pending":
            return None

        created = self.task_service.create_task(
            TaskCreate(
                title=edits.title or review.title,
                subject=edits.subject or review.subject,
                description=(
                    edits.description
                    if edits.description is not None
                    else review.description
                ),
                deadline=edits.deadline if edits.deadline is not None else review.deadline,
                category=edits.category or review.category,
                priority=edits.priority or review.priority,
                status=TaskStatus.NOT_STARTED,
                source=review.source,
                source_reference=review.source_reference,
                confidence=review.confidence,
            )
        )
        self.review_repo.update_status(review_id, "approved")
        return created

    def dismiss_review(self, review_id: str) -> bool:
        review = self.review_repo.get_by_id(review_id)
        if not review:
            return False
        return self.review_repo.update_status(review_id, "dismissed")
