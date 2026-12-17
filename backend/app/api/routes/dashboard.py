"""Dashboard summary and weekly productivity endpoints."""

from fastapi import APIRouter, Depends

from app.api.dependencies import get_task_service
from app.schemas.task_schema import DashboardSummaryResponse
from app.services.task_service import TaskService

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])


@router.get("", response_model=DashboardSummaryResponse)
def get_dashboard(
    service: TaskService = Depends(get_task_service),
) -> DashboardSummaryResponse:
    return service.get_dashboard_summary()
