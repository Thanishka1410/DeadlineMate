"""Duplicate detection and manual task merging service."""

from dataclasses import dataclass
from difflib import SequenceMatcher
import hashlib
import re
from typing import List, Optional, Set, Tuple

from app.database.repository import TaskRepository
from app.models.task import TaskEntity
from app.utils.date_parser import parse_iso_datetime, utc_now_iso
from app.utils.validators import normalize_title_for_matching

_SUBJECT_ALIASES = {
    "dbms": "dbms",
    "database management system": "dbms",
    "database management systems": "dbms",
    "cn": "cn",
    "computer network": "cn",
    "computer networks": "cn",
    "os": "os",
    "operating system": "os",
    "operating systems": "os",
    "se": "se",
    "software engineering": "se",
    "dsa": "dsa",
    "data structures": "dsa",
    "data structures and algorithms": "dsa",
    "ai": "ai",
    "artificial intelligence": "ai",
    "ml": "ml",
    "machine learning": "ml",
}

_STOPWORDS = {"the", "a", "an", "for", "of", "on", "by", "to", "in", "and", "task"}


@dataclass
class DuplicateDecision:
    match_type: str  # "exact_duplicate" | "uncertain_match" | "unique"
    matched_task: Optional[TaskEntity]
    similarity_score: float
    reason: str


def compute_content_fingerprint(text: str) -> str:
    """Return deterministic SHA-256 fingerprint for source deduplication."""
    normalized = re.sub(r"\s+", " ", text.strip().lower())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def normalize_subject(subject: str) -> str:
    cleaned = re.sub(r"\s+", " ", subject.strip().lower())
    return _SUBJECT_ALIASES.get(cleaned, cleaned)


def _extract_numbers(text: str) -> Set[str]:
    return set(re.findall(r"\b\d+\b", text))


def _title_similarity(a: str, b: str) -> float:
    norm_a = normalize_title_for_matching(a)
    norm_b = normalize_title_for_matching(b)
    if not norm_a or not norm_b:
        return 0.0
    if norm_a == norm_b:
        return 1.0

    tokens_a = {t for t in norm_a.split() if t not in _STOPWORDS}
    tokens_b = {t for t in norm_b.split() if t not in _STOPWORDS}
    jaccard = (
        len(tokens_a & tokens_b) / len(tokens_a | tokens_b)
        if (tokens_a or tokens_b)
        else 0.0
    )
    seq = SequenceMatcher(None, norm_a, norm_b).ratio()
    return round(0.5 * jaccard + 0.5 * seq, 4)


class DuplicateService:
    """Detects duplicate academic tasks across Gmail, Classroom, Share, and manual entry."""

    def __init__(self, task_repo: TaskRepository) -> None:
        self.task_repo = task_repo

    def evaluate_candidate(
        self,
        title: str,
        subject: str,
        deadline: Optional[str],
        source_reference: Optional[str] = None,
    ) -> DuplicateDecision:
        existing_tasks = self.task_repo.list_all()

        # 1. Exact source_reference match
        if source_reference:
            for existing in existing_tasks:
                if existing.source_reference == source_reference:
                    return DuplicateDecision(
                        match_type="exact_duplicate",
                        matched_task=existing,
                        similarity_score=1.0,
                        reason="Exact source_reference match.",
                    )

        cand_subj = normalize_subject(subject)
        cand_nums = _extract_numbers(title)
        cand_dt = parse_iso_datetime(deadline)

        best_uncertain: Optional[Tuple[float, TaskEntity, str]] = None

        for existing in existing_tasks:
            ex_subj = normalize_subject(existing.subject)
            subj_match = (
                cand_subj == ex_subj
                or cand_subj in ("general", "")
                or ex_subj in ("general", "")
            )

            # Never merge distinct numbered items (e.g., Assignment 1 vs Assignment 2)
            ex_nums = _extract_numbers(existing.title)
            if cand_nums and ex_nums and cand_nums != ex_nums:
                continue

            sim = _title_similarity(title, existing.title)
            ex_dt = parse_iso_datetime(existing.deadline)

            hours_apart: Optional[float] = None
            if cand_dt is not None and ex_dt is not None:
                hours_apart = abs((cand_dt - ex_dt).total_seconds()) / 3600.0
                # Deadlines more than 7 days apart belong to different tasks
                if hours_apart > 168:
                    continue

            close_deadline = hours_apart is not None and hours_apart <= 48.0
            one_missing_deadline = (cand_dt is None) or (ex_dt is None)

            if subj_match and sim >= 0.75 and (close_deadline or one_missing_deadline):
                return DuplicateDecision(
                    match_type="exact_duplicate",
                    matched_task=existing,
                    similarity_score=sim,
                    reason=(
                        f"Matched subject '{existing.subject}' and similar title "
                        f"(score={sim:.2f}) with compatible deadline."
                    ),
                )

            if (
                (subj_match and sim >= 0.55 and (hours_apart is None or hours_apart <= 72.0))
                or (sim >= 0.85 and close_deadline)
            ):
                if best_uncertain is None or sim > best_uncertain[0]:
                    best_uncertain = (
                        sim,
                        existing,
                        f"Uncertain similarity ({sim:.2f}) with '{existing.title}'; manual merge recommended.",
                    )

        if best_uncertain is not None:
            score, matched, reason = best_uncertain
            return DuplicateDecision(
                match_type="uncertain_match",
                matched_task=matched,
                similarity_score=score,
                reason=reason,
            )

        return DuplicateDecision(
            match_type="unique",
            matched_task=None,
            similarity_score=0.0,
            reason="No matching existing task found.",
        )

    def merge_tasks(self, primary_task_id: str, duplicate_task_id: str) -> Optional[TaskEntity]:
        """Manually merge a duplicate task into a primary task and remove the duplicate."""
        if primary_task_id == duplicate_task_id:
            return None
        primary = self.task_repo.get_by_id(primary_task_id)
        duplicate = self.task_repo.get_by_id(duplicate_task_id)
        if not primary or not duplicate:
            return None

        merged_description = primary.description
        if duplicate.description and duplicate.description not in merged_description:
            merged_description = (
                f"{merged_description}\n[Merged from {duplicate.source.value}]: {duplicate.description}"
                if merged_description
                else duplicate.description
            )

        merged = TaskEntity(
            id=primary.id,
            title=primary.title,
            subject=primary.subject if primary.subject != "General" else duplicate.subject,
            description=merged_description,
            deadline=primary.deadline or duplicate.deadline,
            category=primary.category,
            priority=primary.priority,
            status=primary.status,
            source=primary.source,
            source_reference=primary.source_reference or duplicate.source_reference,
            confidence=max(primary.confidence, duplicate.confidence),
            created_at=primary.created_at,
            updated_at=utc_now_iso(),
        )
        saved = self.task_repo.update(merged)
        self.task_repo.delete(duplicate_task_id)
        return saved
