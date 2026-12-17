"""Gmail OAuth 2.0 and academic email synchronization endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies import get_gmail_service
from app.services.gmail_service import GmailService

router = APIRouter(prefix="/api/v1/gmail", tags=["Gmail Integration"])


@router.get("/auth-url")
def get_gmail_auth_url(
    service: GmailService = Depends(get_gmail_service),
) -> dict:
    try:
        url = service.get_authorization_url()
        return {"authorization_url": url, "oauth_configured": True}
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get("/callback")
def gmail_oauth_callback(
    code: str = Query(...),
    service: GmailService = Depends(get_gmail_service),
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
def sync_gmail(
    use_mock: Optional[bool] = Query(default=None),
    timezone: str = Query(default="Asia/Kolkata"),
    service: GmailService = Depends(get_gmail_service),
) -> dict:
    summary = service.sync_emails(use_mock=use_mock, timezone=timezone)
    return {
        "provider": summary.provider,
        "used_mock": summary.used_mock,
        "emails_scanned": summary.emails_scanned,
        "emails_skipped_processed": summary.emails_skipped_processed,
        "tasks_created": summary.tasks_created,
        "tasks_queued_review": summary.tasks_queued_review,
        "duplicates_skipped": summary.duplicates_skipped,
        "uncertain_duplicates": summary.uncertain_duplicates,
        "synced_at": summary.synced_at,
    }


@router.post("/disconnect")
def disconnect_gmail(
    service: GmailService = Depends(get_gmail_service),
) -> dict:
    integration = service.disconnect()
    return {
        "provider": integration.provider,
        "connection_status": integration.connection_status,
    }
