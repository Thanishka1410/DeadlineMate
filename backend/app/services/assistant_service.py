"""Database-grounded AI Student Assistant service (zero hallucination)."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
import logging
import re
from typing import Dict, List, Optional

from google import genai

from app.config import Settings
from app.database.repository import TaskRepository, UserRepository
from app.models.task import TaskPriority, TaskStatus
from app.schemas.task_schema import TaskResponse
from app.services.task_service import TaskService, _entity_to_response
from app.utils.date_parser import get_zoneinfo, parse_iso_datetime, utc_now

logger = logging.getLogger(__name__)

_PRIORITY_RANK = {
    TaskPriority.HIGH: 0,
    TaskPriority.MEDIUM: 1,
    TaskPriority.LOW: 2,
}


@dataclass
class AssistantReply:
    answer: str
    intent: str
    referenced_tasks: List[TaskResponse]
    same_day_collisions: Dict[str, List[str]]
    used_mock: bool
    model_used: str


class AssistantService:
    """Answers student deadline questions strictly from SQLite queries."""

    def __init__(
        self,
        settings: Settings,
        task_repo: TaskRepository,
        user_repo: UserRepository,
        task_service: TaskService,
    ) -> None:
        self.settings = settings
        self.task_repo = task_repo
        self.user_repo = user_repo
        self.task_service = task_service

    def answer_question(
        self,
        question: str,
        reference_time: Optional[datetime] = None,
    ) -> AssistantReply:
        now = reference_time or utc_now()
        self.task_service.sync_overdue_tasks(reference_time=now)

        user = self.user_repo.get_default_user()
        tz_name = user.timezone if user else self.settings.default_timezone
        tz = get_zoneinfo(tz_name)
        now_local = now.astimezone(tz)
        today_local = now_local.date()
        week_end = today_local + timedelta(days=7)

        all_tasks = self.task_repo.list_all()
        pending = [t for t in all_tasks if t.status != TaskStatus.COMPLETED]
        overdue = [t for t in pending if t.status == TaskStatus.OVERDUE]

        due_today: List = []
        due_this_week: List = []
        by_day: Dict[str, List[str]] = defaultdict(list)

        for t in pending:
            dl = parse_iso_datetime(t.deadline)
            if dl is None:
                continue
            d_local = dl.astimezone(tz).date()
            by_day[d_local.isoformat()].append(f"{t.title} ({t.subject})")
            if d_local == today_local:
                due_today.append(t)
            if today_local <= d_local <= week_end:
                due_this_week.append(t)

        collisions = {day: titles for day, titles in by_day.items() if len(titles) >= 2}

        q_lower = question.lower().strip()

        # Check if question mentions a specific subject present in the user's DB
        db_subjects = {t.subject for t in all_tasks if t.subject}
        matched_subject: Optional[str] = None
        for subj in sorted(db_subjects, key=len, reverse=True):
            if re.search(rf"\b{re.escape(subj.lower())}\b", q_lower):
                matched_subject = subj
                break

        if matched_subject:
            intent = "subject_filter"
            selected = [t for t in pending if t.subject.lower() == matched_subject.lower()]
        elif "overdue" in q_lower:
            intent = "overdue"
            selected = overdue
        elif "same day" in q_lower or "multiple" in q_lower or "clash" in q_lower or "collision" in q_lower:
            intent = "same_day_collisions"
            collision_days = set(collisions.keys())
            selected = [
                t for t in pending
                if (dl := parse_iso_datetime(t.deadline)) is not None
                and dl.astimezone(tz).date().isoformat() in collision_days
            ]
        elif "week" in q_lower:
            intent = "due_this_week"
            selected = due_this_week
        elif "priorit" in q_lower or "first" in q_lower:
            intent = "prioritize"
            selected = sorted(
                pending,
                key=lambda t: (
                    0 if t.status == TaskStatus.OVERDUE else 1,
                    _PRIORITY_RANK.get(t.priority, 1),
                    t.deadline or "9999-12-31T23:59:59+00:00",
                ),
            )[:5]
        elif "today" in q_lower:
            intent = "due_today"
            selected = due_today if due_today else overdue[:3]
        else:
            intent = "general_pending"
            selected = pending[:6]

        referenced = [_entity_to_response(t) for t in selected]
        deterministic_answer = self._format_deterministic_answer(
            intent=intent,
            matched_subject=matched_subject,
            referenced=referenced,
            due_today_count=len(due_today),
            overdue_count=len(overdue),
            collisions=collisions,
            tz_name=tz_name,
        )

        # Optional Gemini natural-language phrasing strictly grounded in queried rows
        if self.settings.gemini_api_key.strip():
            try:
                gemini_answer = self._format_with_gemini(
                    question=question,
                    intent=intent,
                    referenced=referenced,
                    collisions=collisions,
                    tz_name=tz_name,
                )
                return AssistantReply(
                    answer=gemini_answer,
                    intent=intent,
                    referenced_tasks=referenced,
                    same_day_collisions=collisions,
                    used_mock=False,
                    model_used=self.settings.gemini_model,
                )
            except Exception as exc:
                logger.warning("Gemini assistant formatting failed (%s); using deterministic reply.", exc)

        return AssistantReply(
            answer=deterministic_answer,
            intent=intent,
            referenced_tasks=referenced,
            same_day_collisions=collisions,
            used_mock=True,
            model_used="deterministic-db-assistant",
        )

    def _format_deterministic_answer(
        self,
        intent: str,
        matched_subject: Optional[str],
        referenced: List[TaskResponse],
        due_today_count: int,
        overdue_count: int,
        collisions: Dict[str, List[str]],
        tz_name: str,
    ) -> str:
        if intent == "same_day_collisions":
            if not collisions:
                return "You do not have multiple pending deadlines on the same day."
            lines = [f"- {day}: {', '.join(items)}" for day, items in sorted(collisions.items())]
            return "You have multiple deadlines on the following day(s):\n" + "\n".join(lines)

        if not referenced:
            if intent == "overdue":
                return "Great news — you have 0 overdue tasks."
            if intent == "due_today":
                return "Nothing is due today."
            if matched_subject:
                return f"You have no pending tasks for {matched_subject}."
            return "You have no pending tasks in your database right now."

        lines = []
        for idx, t in enumerate(referenced, start=1):
            dl_label = t.deadline[:10] if t.deadline else "No deadline"
            lines.append(f"{idx}. {t.title} [{t.subject}] — {t.status}, {t.priority} priority, due {dl_label}")

        header = {
            "overdue": f"You have {overdue_count} overdue task(s):",
            "due_today": (
                f"You have {due_today_count} task(s) due today:"
                if due_today_count
                else "Nothing is due strictly today, but here are urgent overdue items:"
            ),
            "due_this_week": f"Tasks due within the next 7 days ({len(referenced)}):",
            "subject_filter": f"Pending {matched_subject} tasks ({len(referenced)}):",
            "prioritize": "Recommended priority order based on overdue status, priority, and due date:",
            "general_pending": f"Here are your upcoming pending tasks ({len(referenced)}):",
        }[intent]

        return f"{header}\n" + "\n".join(lines) + f"\n(Timezone: {tz_name})"

    def _format_with_gemini(
        self,
        question: str,
        intent: str,
        referenced: List[TaskResponse],
        collisions: Dict[str, List[str]],
        tz_name: str,
    ) -> str:
        client = genai.Client(api_key=self.settings.gemini_api_key.strip())
        facts_json = json.dumps(
            {
                "intent": intent,
                "timezone": tz_name,
                "tasks": [t.model_dump(mode="json") for t in referenced],
                "same_day_collisions": collisions,
            },
            indent=2,
        )
        prompt = f"""You are DeadlineMate AI Student Assistant.
Answer the student's question concisely using ONLY the verified database facts below.
STRICT RULE: Never invent, guess, or mention any task, subject, or date not present in the JSON facts.

Student Question: {question}

Verified Database Facts:
{facts_json}
"""
        resp = client.models.generate_content(
            model=self.settings.gemini_model,
            contents=prompt,
        )
        text = (resp.text or "").strip()
        if not text:
            raise ValueError("Empty Gemini assistant reply.")
        return text
