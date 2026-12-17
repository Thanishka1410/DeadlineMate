"""User profile and integration status endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies import get_integration_repository, get_user_repository
from app.database.repository import IntegrationRepository, UserRepository
from app.models.user import UserEntity
from app.schemas.task_schema import (
    IntegrationStatusResponse,
    UserProfileSchema,
    UserProfileUpdate,
)
from app.utils.date_parser import get_zoneinfo, utc_now_iso

router = APIRouter(prefix="/api/v1", tags=["Users & Integrations"])


@router.get("/users/me", response_model=UserProfileSchema)
def get_current_user(
    user_repo: UserRepository = Depends(get_user_repository),
) -> UserProfileSchema:
    user = user_repo.get_default_user()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Default user profile not found.",
        )
    return UserProfileSchema(
        id=user.id,
        name=user.name,
        email=user.email,
        timezone=user.timezone,
        created_at=user.created_at,
    )


@router.put("/users/me", response_model=UserProfileSchema)
def update_current_user(
    payload: UserProfileUpdate,
    user_repo: UserRepository = Depends(get_user_repository),
) -> UserProfileSchema:
    existing = user_repo.get_default_user()
    now_iso = utc_now_iso()
    tz = payload.timezone or (existing.timezone if existing else "Asia/Kolkata")
    resolved_tz = get_zoneinfo(tz).key
    updated = UserEntity(
        id=existing.id if existing else "default-student",
        name=payload.name if payload.name is not None else (existing.name if existing else "Student"),
        email=payload.email if payload.email is not None else (existing.email if existing else "student@deadlinemate.local"),
        timezone=resolved_tz,
        created_at=existing.created_at if existing else now_iso,
    )
    saved = user_repo.upsert_user(updated)
    return UserProfileSchema(
        id=saved.id,
        name=saved.name,
        email=saved.email,
        timezone=saved.timezone,
        created_at=saved.created_at,
    )


@router.get("/integrations", response_model=List[IntegrationStatusResponse])
def list_integrations(
    integration_repo: IntegrationRepository = Depends(get_integration_repository),
) -> List[IntegrationStatusResponse]:
    items = integration_repo.list_all()
    return [
        IntegrationStatusResponse(
            id=item.id,
            provider=item.provider,
            connection_status=item.connection_status,
            last_sync_at=item.last_sync_at,
            is_mock=(item.credential_reference or "").startswith("mock://"),
        )
        for item in items
    ]
