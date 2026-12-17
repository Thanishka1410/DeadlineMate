"""Integration and service tests covering Phases 3 through 6."""

from datetime import datetime, timedelta, timezone
import io

from fastapi.testclient import TestClient
import fitz
from PIL import Image

from app.database.connection import DatabaseConnectionManager
from app.database.repository import (
    SQLiteNotificationRepository,
    SQLiteTaskRepository,
    SQLiteUserRepository,
)
from app.models.task import TaskCategory, TaskPriority, TaskSource, TaskStatus
from app.schemas.task_schema import TaskCreate
from app.services.notification_service import NotificationPreferences, NotificationService
from app.services.task_service import TaskService


def _make_multipage_pdf_bytes(pages: list[str]) -> bytes:
    doc = fitz.open()
    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _make_png_bytes() -> bytes:
    img = Image.new("RGB", (120, 60), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_phase3_multipage_pdf_extraction_and_share_intent(client: TestClient) -> None:
    pdf_bytes = _make_multipage_pdf_bytes(
        [
            "Department Notice: Students must submit the DBMS assignment by December 20.",
            "Page 2 Addendum: Complete the CN lab record tomorrow at 5 PM.",
        ]
    )
    resp = client.post(
        "/api/v1/documents/extract",
        files={"file": ("notice.pdf", pdf_bytes, "application/pdf")},
        data={"timezone": "Asia/Kolkata", "auto_save": "true"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["file_type"] == "pdf"
    assert data["page_count"] == 2
    assert data["ocr_engine"] == "pymupdf"
    assert data["is_academic"] is True
    assert len(data["extraction"]["tasks"]) == 2
    assert client.get("/api/v1/tasks").json()["total"] == 2

    # Unsupported extension rejected cleanly
    bad_resp = client.post(
        "/api/v1/documents/extract",
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_resp.status_code == 400

    # Image upload returns mock OCR clearly labeled when server Vision OCR isn't used
    img_resp = client.post(
        "/api/v1/documents/extract",
        files={"file": ("board.png", _make_png_bytes(), "image/png")},
    )
    assert img_resp.status_code == 200
    assert img_resp.json()["used_mock_ocr"] is True

    # WhatsApp Share Intent & on-device ML Kit OCR text endpoints
    share_resp = client.post(
        "/api/v1/documents/share-text",
        json={
            "text": "Reminder: OS seminar presentation on December 24.",
            "source": "WhatsApp Share",
        },
    )
    assert share_resp.status_code == 200
    assert len(share_resp.json()["tasks"]) == 1

    ocr_resp = client.post(
        "/api/v1/documents/ocr-text",
        json={"text": "Submit AI project report on December 28."},
    )
    assert ocr_resp.status_code == 200
    assert len(ocr_resp.json()["tasks"]) == 1


def test_phase4_and_5_gmail_classroom_sync_and_duplicate_detection(
    client: TestClient,
) -> None:
    # 1. Mock Gmail sync creates tasks and records processed message IDs
    gmail_1 = client.post("/api/v1/gmail/sync", params={"use_mock": "true"})
    assert gmail_1.status_code == 200
    g1 = gmail_1.json()
    assert g1["used_mock"] is True
    assert g1["emails_scanned"] == 2
    assert g1["tasks_created"] >= 1

    # 2. Second Gmail sync skips already-processed messages (idempotency)
    gmail_2 = client.post("/api/v1/gmail/sync", params={"use_mock": "true"})
    assert gmail_2.status_code == 200
    assert gmail_2.json()["emails_scanned"] == 0
    assert gmail_2.json()["emails_skipped_processed"] == 2

    # 3. Google Classroom mock sync detects "DBMS Assignment 3" as cross-source duplicate!
    cr_1 = client.post("/api/v1/classroom/sync", params={"use_mock": "true"})
    assert cr_1.status_code == 200
    c1 = cr_1.json()
    assert c1["used_mock"] is True
    assert c1["duplicates_skipped"] >= 1
    assert c1["tasks_created"] >= 1

    # 4. Numbered near-miss tasks (Assignment 1 vs Assignment 2) must NOT auto-merge
    t1 = client.post(
        "/api/v1/tasks",
        json={
            "title": "DSA Assignment 1",
            "subject": "DSA",
            "deadline": "2026-12-20T18:00:00Z",
            "category": "Assignment",
        },
    ).json()
    dup_check = client.post(
        "/api/v1/tasks/check-duplicate",
        json={
            "title": "DSA Assignment 2",
            "subject": "DSA",
            "deadline": "2026-12-20T18:00:00Z",
        },
    ).json()
    assert dup_check["match_type"] == "unique"

    # 5. Manual merge endpoint combines duplicate into primary and removes duplicate
    t2 = client.post(
        "/api/v1/tasks",
        json={
            "title": "DSA Assignment One",
            "subject": "DSA",
            "description": "Extra notes from WhatsApp",
            "category": "Assignment",
            "source": "WhatsApp Share",
        },
    ).json()
    merged = client.post(
        "/api/v1/tasks/merge",
        json={"primary_task_id": t1["id"], "duplicate_task_id": t2["id"]},
    )
    assert merged.status_code == 200
    assert "Extra notes from WhatsApp" in merged.json()["description"]
    assert client.get(f"/api/v1/tasks/{t2['id']}").status_code == 404


def test_phase6_notifications_lifecycle_and_assistant_grounding(
    client: TestClient,
    db_manager: DatabaseConnectionManager,
) -> None:
    now = datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc)
    task_repo = SQLiteTaskRepository(db_manager)
    notif_repo = SQLiteNotificationRepository(db_manager)
    user_repo = SQLiteUserRepository(db_manager)
    task_service = TaskService(task_repo, user_repo)
    notif_service = NotificationService(task_repo, notif_repo, user_repo)

    created = task_service.create_task(
        TaskCreate(
            title="DBMS Project Demo",
            subject="DBMS",
            deadline=(now + timedelta(days=5)).isoformat(),
            category=TaskCategory.PROJECT,
            priority=TaskPriority.HIGH,
        )
    )
    entity = task_repo.get_by_id(created.id)
    assert entity is not None

    scheduled = notif_service.sync_for_task(
        entity,
        prefs=NotificationPreferences(
            three_days_before=True,
            one_day_before=True,
            deadline_day=True,
            overdue=True,
        ),
        reference_time=now,
    )
    types = {n.notification_type for n in scheduled}
    assert types == {"three_days_before", "one_day_before", "deadline_day", "overdue"}

    # Completing a task cancels pending notifications
    task_service.complete_task(created.id)
    notif_service.cancel_for_task(created.id)
    assert notif_service.list_for_task(created.id) == []

    # AI Student Assistant DB-grounded queries
    client.post(
        "/api/v1/tasks",
        json={
            "title": "DBMS Normalization Homework",
            "subject": "DBMS",
            "deadline": "2026-12-20T18:00:00Z",
            "category": "Assignment",
            "priority": "High",
        },
    )
    client.post(
        "/api/v1/tasks",
        json={
            "title": "CN Lab Viva",
            "subject": "CN",
            "deadline": "2026-12-20T15:00:00Z",
            "category": "Examination",
            "priority": "High",
        },
    )

    dbms_chat = client.post(
        "/api/v1/assistant/chat",
        json={"question": "Show my pending DBMS assignments."},
    )
    assert dbms_chat.status_code == 200
    assert dbms_chat.json()["intent"] == "subject_filter"
    assert any("DBMS Normalization Homework" in t["title"] for t in dbms_chat.json()["referenced_tasks"])

    collision_chat = client.post(
        "/api/v1/assistant/chat",
        json={"question": "Do I have multiple deadlines on the same day?"},
    )
    assert collision_chat.status_code == 200
    assert collision_chat.json()["intent"] == "same_day_collisions"
    assert "2026-12-20" in collision_chat.json()["same_day_collisions"]
