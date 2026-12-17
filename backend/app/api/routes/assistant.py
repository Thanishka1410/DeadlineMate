"""Database-grounded AI Student Assistant endpoint."""

from typing import Dict, List

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.dependencies import get_assistant_service
from app.schemas.task_schema import TaskResponse
from app.services.assistant_service import AssistantService

router = APIRouter(prefix="/api/v1/assistant", tags=["AI Assistant"])


class AssistantChatRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)


class AssistantChatResponse(BaseModel):
    answer: str
    intent: str
    referenced_tasks: List[TaskResponse]
    same_day_collisions: Dict[str, List[str]]
    used_mock: bool
    model_used: str


@router.post("/chat", response_model=AssistantChatResponse)
def assistant_chat(
    payload: AssistantChatRequest,
    service: AssistantService = Depends(get_assistant_service),
) -> AssistantChatResponse:
    reply = service.answer_question(payload.question)
    return AssistantChatResponse(
        answer=reply.answer,
        intent=reply.intent,
        referenced_tasks=reply.referenced_tasks,
        same_day_collisions=reply.same_day_collisions,
        used_mock=reply.used_mock,
        model_used=reply.model_used,
    )
