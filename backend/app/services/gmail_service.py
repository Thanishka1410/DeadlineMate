"""Gmail OAuth 2.0 integration and incremental academic email sync service."""

import base64
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
import uuid

from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

from app.config import Settings
from app.database.repository import (
    IntegrationRepository,
    ProcessedSourceRepository,
    TaskRepository,
)
from app.models.task import TaskSource
from app.models.user import IntegrationEntity, ProcessedSourceEntity
from app.schemas.extraction_schema import ExtractionRequest
from app.services.duplicate_service import DuplicateService, compute_content_fingerprint
from app.services.extraction_service import ExtractionService
from app.utils.date_parser import utc_now_iso

logger = logging.getLogger(__name__)

# Minimum required read-only Gmail scope
GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
ACADEMIC_GMAIL_QUERY = (
    "newer_than:30d (assignment OR deadline OR submit OR exam OR quiz OR "
    "lab OR seminar OR project OR presentation OR fee)"
)


@dataclass
class GmailSyncSummary:
    provider: str
    used_mock: bool
    emails_scanned: int
    emails_skipped_processed: int
    tasks_created: int
    tasks_queued_review: int
    duplicates_skipped: int
    uncertain_duplicates: List[Dict[str, Any]]
    synced_at: str


def _decode_b64(data: str) -> str:
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8", errors="replace")


def _extract_email_body(payload: Dict[str, Any]) -> str:
    """Recursively extract plain-text body without storing raw HTML/attachments."""
    mime_type = payload.get("mimeType", "")
    body_data = (payload.get("body") or {}).get("data")
    if mime_type == "text/plain" and body_data:
        return _decode_b64(body_data)

    parts = payload.get("parts") or []
    for part in parts:
        text = _extract_email_body(part)
        if text:
            return text

    if mime_type == "text/html" and body_data:
        html = _decode_b64(body_data)
        return re.sub(r"<[^>]+>", " ", html)
    return ""


class GmailService:
    """Handles OAuth 2.0 flow, token persistence, incremental sync, and mock test mode."""

    def __init__(
        self,
        settings: Settings,
        integration_repo: IntegrationRepository,
        processed_repo: ProcessedSourceRepository,
        task_repo: TaskRepository,
        extraction_service: ExtractionService,
        duplicate_service: DuplicateService,
    ) -> None:
        self.settings = settings
        self.integration_repo = integration_repo
        self.processed_repo = processed_repo
        self.task_repo = task_repo
        self.extraction_service = extraction_service
        self.duplicate_service = duplicate_service

    @property
    def token_path(self) -> Path:
        base_dir = self.settings.resolved_database_path.parent
        token_dir = base_dir / "tokens"
        token_dir.mkdir(parents=True, exist_ok=True)
        return token_dir / "gmail_oauth_token.json"

    @property
    def oauth_configured(self) -> bool:
        return bool(
            self.settings.google_oauth_client_id.strip()
            and self.settings.google_oauth_client_secret.strip()
        )

    def _client_config(self) -> Dict[str, Any]:
        return {
            "web": {
                "client_id": self.settings.google_oauth_client_id,
                "client_secret": self.settings.google_oauth_client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [self.settings.google_oauth_redirect_uri],
            }
        }

    def get_authorization_url(self) -> str:
        if not self.oauth_configured:
            raise ValueError(
                "Google OAuth client credentials are not configured in environment variables."
            )
        flow = Flow.from_client_config(
            self._client_config(),
            scopes=GMAIL_SCOPES,
            redirect_uri=self.settings.google_oauth_redirect_uri,
        )
        auth_url, _ = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )
        return auth_url

    def complete_oauth_callback(self, code: str) -> IntegrationEntity:
        if not self.oauth_configured:
            raise ValueError("Google OAuth client credentials are not configured.")
        flow = Flow.from_client_config(
            self._client_config(),
            scopes=GMAIL_SCOPES,
            redirect_uri=self.settings.google_oauth_redirect_uri,
        )
        flow.fetch_token(code=code)
        creds = flow.credentials
        self.token_path.write_text(creds.to_json(), encoding="utf-8")

        entity = IntegrationEntity(
            id="int-gmail",
            provider="gmail",
            connection_status="connected",
            last_sync_at=None,
            credential_reference=str(self.token_path),
        )
        return self.integration_repo.upsert(entity)

    def disconnect(self) -> IntegrationEntity:
        if self.token_path.exists():
            self.token_path.unlink()
        return self.integration_repo.upsert(
            IntegrationEntity(
                id="int-gmail",
                provider="gmail",
                connection_status="disconnected",
                last_sync_at=None,
                credential_reference=None,
            )
        )

    def _load_credentials(self) -> Optional[Credentials]:
        if not self.token_path.exists():
            return None
        creds = Credentials.from_authorized_user_file(str(self.token_path), GMAIL_SCOPES)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(GoogleAuthRequest())
            self.token_path.write_text(creds.to_json(), encoding="utf-8")
        return creds if creds and creds.valid else None

    def _fetch_live_messages(self, max_results: int = 15) -> List[Dict[str, str]]:
        creds = self._load_credentials()
        if not creds:
            raise ValueError("Gmail OAuth token missing or invalid. Please connect Gmail first.")

        service = build("gmail", "v1", credentials=creds, cache_discovery=False)
        listed = (
            service.users()
            .messages()
            .list(userId="me", q=ACADEMIC_GMAIL_QUERY, maxResults=max_results)
            .execute()
        )
        messages_meta = listed.get("messages") or []
        results: List[Dict[str, str]] = []

        for meta in messages_meta:
            msg_id = meta["id"]
            if self.processed_repo.exists("gmail", msg_id):
                results.append({"id": msg_id, "already_processed": "true"})
                continue

            msg = (
                service.users()
                .messages()
                .get(userId="me", id=msg_id, format="full")
                .execute()
            )
            headers = {
                h["name"].lower(): h["value"]
                for h in (msg.get("payload") or {}).get("headers", [])
            }
            subject = headers.get("subject", "")
            date_hdr = headers.get("date", "")
            body = _extract_email_body(msg.get("payload") or {})
            try:
                ts = parsedate_to_datetime(date_hdr).isoformat() if date_hdr else utc_now_iso()
            except Exception:
                ts = utc_now_iso()

            results.append(
                {
                    "id": msg_id,
                    "subject": subject,
                    "body": body,
                    "timestamp": ts,
                    "already_processed": "false",
                }
            )
        return results

    @staticmethod
    def _mock_messages() -> List[Dict[str, str]]:
        now_iso = utc_now_iso()
        return [
            {
                "id": "mock-gmail-001",
                "subject": "DBMS Assignment 3 Deadline Notice",
                "body": "Students must submit the DBMS Assignment 3 on B+ Trees by December 22.",
                "timestamp": now_iso,
                "already_processed": "false",
            },
            {
                "id": "mock-gmail-002",
                "subject": "CN Lab Record & OS Seminar",
                "body": "Complete the CN Lab Record tomorrow at 5 PM. Prepare OS Seminar next week.",
                "timestamp": now_iso,
                "already_processed": "false",
            },
        ]

    def sync_emails(
        self,
        use_mock: Optional[bool] = None,
        timezone: str = "Asia/Kolkata",
    ) -> GmailSyncSummary:
        creds = self._load_credentials() if (use_mock is not True and self.oauth_configured) else None
        running_mock = use_mock is True or creds is None

        if running_mock:
            messages = self._mock_messages()
        else:
            messages = self._fetch_live_messages()

        scanned = 0
        skipped_processed = 0
        tasks_created = 0
        tasks_queued_review = 0
        duplicates_skipped = 0
        uncertain_duplicates: List[Dict[str, Any]] = []

        for msg in messages:
            msg_id = msg["id"]
            if msg.get("already_processed") == "true" or self.processed_repo.exists("gmail", msg_id):
                skipped_processed += 1
                continue

            scanned += 1
            combined_text = f"{msg.get('subject', '')}\n{msg.get('body', '')}".strip()
            source_ref = f"gmail://{msg_id}"

            # Run extraction in preview mode first so DuplicateService checks before saving
            preview = self.extraction_service.extract_and_process(
                ExtractionRequest(
                    text=combined_text,
                    source=TaskSource.GMAIL,
                    source_reference=source_ref,
                    announcement_timestamp=msg.get("timestamp"),
                    timezone=timezone,
                    auto_save=False,
                )
            )

            for cand in preview.tasks:
                dup = self.duplicate_service.evaluate_candidate(
                    title=cand.title,
                    subject=cand.subject,
                    deadline=cand.deadline,
                    source_reference=source_ref,
                )
                if dup.match_type == "exact_duplicate":
                    duplicates_skipped += 1
                    continue
                if dup.match_type == "uncertain_match" and dup.matched_task is not None:
                    uncertain_duplicates.append(
                        {
                            "candidate_title": cand.title,
                            "existing_task_id": dup.matched_task.id,
                            "existing_title": dup.matched_task.title,
                            "similarity_score": dup.similarity_score,
                            "reason": dup.reason,
                        }
                    )

                # Process normally (high -> auto-save, med/low -> review queue)
                single_res = self.extraction_service.extract_and_process(
                    ExtractionRequest(
                        text=cand.description or combined_text,
                        source=TaskSource.GMAIL,
                        source_reference=source_ref,
                        announcement_timestamp=msg.get("timestamp"),
                        timezone=timezone,
                        auto_save=True,
                    )
                )
                tasks_created += single_res.auto_saved_count
                tasks_queued_review += (
                    single_res.review_required_count + single_res.needs_input_count
                )

            self.processed_repo.record(
                ProcessedSourceEntity(
                    id=str(uuid.uuid4()),
                    provider="gmail",
                    source_id=msg_id,
                    processed_at=utc_now_iso(),
                    content_fingerprint=compute_content_fingerprint(combined_text),
                )
            )

        synced_at = utc_now_iso()
        self.integration_repo.upsert(
            IntegrationEntity(
                id="int-gmail",
                provider="gmail",
                connection_status="mock_connected" if running_mock else "connected",
                last_sync_at=synced_at,
                credential_reference=(
                    "mock://gmail/dev-sandbox" if running_mock else str(self.token_path)
                ),
            )
        )

        return GmailSyncSummary(
            provider="gmail",
            used_mock=running_mock,
            emails_scanned=scanned,
            emails_skipped_processed=skipped_processed,
            tasks_created=tasks_created,
            tasks_queued_review=tasks_queued_review,
            duplicates_skipped=duplicates_skipped,
            uncertain_duplicates=uncertain_duplicates,
            synced_at=synced_at,
        )
