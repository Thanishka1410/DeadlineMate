"""Notification scheduling and preference sync endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.api.dependencies import get_notification_service, get_task_repository
from app.database.repository import TaskRepository
from app.services.notification_service import NotificationPreferences, NotificationService

router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications"])


class NotificationScheduleRequest(BaseModel):
    three_days_before: bool = True
    one_day_before: bool = True
    deadline_day: bool = True
    overdue: bool = True
    custom_days_before: Optional[int] = Field(default=None, ge=1, le=30)
    deadline_day_hour: int = Field(default=9, ge=0, le=23)


class NotificationItemResponse(BaseModel):
    id: str
    task_id: str
    scheduled_at: str
    notification_type: str
    delivery_status: str


@router.post("/sync-all")
def sync_all_notifications(
    prefs: NotificationScheduleRequest,
    service: NotificationService = Depends(get_notification_service),
) -> dict:
    total = service.sync_all_tasks(
        prefs=NotificationPreferences(
            three_days_before=prefs.three_days_before,
            one_day_before=prefs.one_day_before,
            deadline_day=prefs.deadline_day,
            overdue=prefs.overdue,
            custom_days_before=prefs.custom_days_before,
            deadline_day_hour=prefs.deadline_day_hour,
        )
    )
    return {"scheduled_count": total}


@router.get("/task/{task_id}", response_model=List[NotificationItemResponse])
def list_task_notifications(
    task_id: str,
    task_repo: TaskRepository = Depends(get_task_repository),
    service: NotificationService = Depends(get_notification_service),
) -> List[NotificationItemResponse]:
    if not task_repo.get_by_id(task_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Task '{task_id}' not found.",
        )
    return [
        NotificationItemResponse(
            id=n.id,
            task_id=n.task_id,
            scheduled_at=n.scheduled_at,
            notification_type=n.notification_type,
            delivery_status=n.delivery_status,
        )
        for n in service.list_for_task(task_id)
    ]
