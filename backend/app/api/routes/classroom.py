"""Google Classroom OAuth 2.0 and coursework sync endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import get_classroom_service
from app.services.classroom_service import ClassroomService

router = APIRouter(prefix="/api/v1/classroom", tags=["Google Classroom"])


@router.get("/auth-url")
def get_classroom_auth_url(
    service: ClassroomService = Depends(get_classroom_service),
) -> dict:
    try:
        return {"authorization_url": service.get_authorization_url(), "oauth_configured": True}
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get("/callback")
def classroom_oauth_callback(
    code: str = Query(...),
    service: ClassroomService = Depends(get_classroom_service),
) -> dict:
    try:
        integration = service.complete_oauth_callback(code)
        return {
            "provider": integration.provider,
            "connection_status": integration.connection_status,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"OAuth callback failed: {exc}",
        ) from exc


@router.post("/sync")
def sync_classroom(
    use_mock: Optional[bool] = Query(default=None),
    service: ClassroomService = Depends(get_classroom_service),
) -> dict:
    summary = service.sync_coursework(use_mock=use_mock)
    return {
        "provider": summary.provider,
        "used_mock": summary.used_mock,
        "courses_scanned": summary.courses_scanned,
        "tasks_created": summary.tasks_created,
        "tasks_updated": summary.tasks_updated,
        "duplicates_skipped": summary.duplicates_skipped,
        "uncertain_duplicates": summary.uncertain_duplicates,
        "synced_at": summary.synced_at,
    }


@router.post("/disconnect")
def disconnect_classroom(
    service: ClassroomService = Depends(get_classroom_service),
) -> dict:
    integration = service.disconnect()
    return {
        "provider": integration.provider,
        "connection_status": integration.connection_status,
    }
