"""Task CRUD, filtering, completion, and overdue synchronization endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.api.dependencies import (
    get_duplicate_service,
    get_notification_service,
    get_task_repository,
    get_task_service,
)
from app.database.repository import TaskRepository
from app.models.task import TaskCategory, TaskPriority, TaskSource, TaskStatus
from app.schemas.task_schema import (
    TaskCreate,
    TaskListResponse,
    TaskResponse,
    TaskUpdate,
)
from app.services.duplicate_service import DuplicateService
from app.services.notification_service import NotificationService
from app.services.task_service import TaskService, _entity_to_response

router = APIRouter(prefix="/api/v1/tasks", tags=["Tasks"])


class DuplicateCheckRequest(BaseModel):
    title: str
    subject: str = "General"
    deadline: Optional[str] = None
    source_reference: Optional[str] = None


class TaskMergeRequest(BaseModel):
    primary_task_id: str
    duplicate_task_id: str


@router.get("", response_model=TaskListResponse)
def list_tasks(
    task_status: Optional[TaskStatus] = Query(default=None, alias="status"),
    category: Optional[TaskCategory] = Query(default=None),
    priority: Optional[TaskPriority] = Query(default=None),
    subject: Optional[str] = Query(default=None),
    source: Optional[TaskSource] = Query(default=None),
    search: Optional[str] = Query(default=None),
    service: TaskService = Depends(get_task_service),
) -> TaskListResponse:
    tasks = service.list_tasks(
        status=task_status,
        category=category,
        priority=priority,
        subject=subject,
        source=source,
        search=search,
    )
    return TaskListResponse(total=len(tasks), tasks=tasks)


@router.post("", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    service: TaskService = Depends(get_task_service),
    task_repo: TaskRepository = Depends(get_task_repository),
    notif_service: NotificationService = Depends(get_notification_service),
) -> TaskResponse:
    created = service.create_task(payload)
    entity = task_repo.get_by_id(created.id)
    if entity:
        notif_service.sync_for_task(entity)
    return created


@router.post("/check-duplicate")
def check_duplicate(
    payload: DuplicateCheckRequest,
    dup_service: DuplicateService = Depends(get_duplicate_service),
) -> dict:
    decision = dup_service.evaluate_candidate(
        title=payload.title,
        subject=payload.subject,
        deadline=payload.deadline,
        source_reference=payload.source_reference,
    )
    return {
        "match_type": decision.match_type,
        "similarity_score": decision.similarity_score,
        "reason": decision.reason,
        "matched_task_id": decision.matched_task.id if decision.matched_task else None,
        "matched_task_title": decision.matched_task.title if decision.matched_task else None,
    }


@router.post("/merge", response_model=TaskResponse)
def merge_tasks(
    payload: TaskMergeRequest,
    dup_service: DuplicateService = Depends(get_duplicate_service),
    notif_service: NotificationService = Depends(get_notification_service),
) -> TaskResponse:
    merged = dup_service.merge_tasks(payload.primary_task_id, payload.duplicate_task_id)
    if not merged:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or both task IDs for merge were not found (or identical).",
        )
    notif_service.cancel_for_task(payload.duplicate_task_id)
    notif_service.sync_for_task(merged)
    return _entity_to_response(merged)


@router.post("/sync-overdue")
def sync_overdue_tasks(
    service: TaskService = Depends(get_task_service),
) -> dict:
    updated_count = service.sync_overdue_tasks()
    return {"updated_overdue_count": updated_count}


@router.post("/seed-demo", status_code=status.HTTP_201_CREATED)
def seed_demo_tasks(
    service: TaskService = Depends(get_task_service),
) -> dict:
    inserted = service.seed_demo_tasks_if_empty()
    return {
        "seeded_count": inserted,
        "message": (
            f"Inserted {inserted} mock academic tasks."
            if inserted > 0
            else "Database already contains tasks; demo seed skipped."
        ),
    }


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: str,
    service: TaskService = Depends(get_task_service),
) -> TaskResponse:
    task = service.get_task(task_id)
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task '{task_id}' not found.",
        )
    return task


@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: str,
    payload: TaskUpdate,
    service: TaskService = Depends(get_task_service),
    task_repo: TaskRepository = Depends(get_task_repository),
    notif_service: NotificationService = Depends(get_notification_service),
) -> TaskResponse:
    updated = service.update_task(task_id, payload)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task '{task_id}' not found.",
        )
    entity = task_repo.get_by_id(task_id)
    if entity:
        notif_service.sync_for_task(entity)
    return updated


@router.post("/{task_id}/complete", response_model=TaskResponse)
def complete_task(
    task_id: str,
    service: TaskService = Depends(get_task_service),
    notif_service: NotificationService = Depends(get_notification_service),
) -> TaskResponse:
    updated = service.complete_task(task_id)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task '{task_id}' not found.",
        )
    notif_service.cancel_for_task(task_id)
    return updated


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: str,
    service: TaskService = Depends(get_task_service),
    notif_service: NotificationService = Depends(get_notification_service),
) -> None:
    notif_service.cancel_for_task(task_id)
    deleted = service.delete_task(task_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task '{task_id}' not found.",
        )
