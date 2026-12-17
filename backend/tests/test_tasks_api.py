"""FastAPI endpoint tests for health, tasks, dashboard, and user profile."""

from datetime import timedelta

from fastapi.testclient import TestClient

from app.utils.date_parser import utc_now


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["app"] == "DeadlineMate AI"


def test_task_lifecycle_and_filtering(client: TestClient) -> None:
    now = utc_now()
    create_resp = client.post(
        "/api/v1/tasks",
        json={
            "title": "DBMS BCNF Assignment",
            "subject": "DBMS",
            "description": "Upload PDF on classroom",
            "deadline": (now + timedelta(days=1)).isoformat(),
            "category": "Assignment",
            "priority": "High",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    task_id = created["id"]
    assert created["status"] == "Not Started"
    assert created["subject"] == "DBMS"

    # Past-deadline task automatically becomes Overdue
    overdue_resp = client.post(
        "/api/v1/tasks",
        json={
            "title": "Missed CN Quiz",
            "subject": "CN",
            "deadline": (now - timedelta(days=1)).isoformat(),
            "category": "Examination",
            "priority": "High",
        },
    )
    assert overdue_resp.status_code == 201
    assert overdue_resp.json()["status"] == "Overdue"

    # Filter by subject
    filtered = client.get("/api/v1/tasks", params={"subject": "DBMS"})
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["tasks"][0]["id"] == task_id

    # Update task
    patch_resp = client.patch(
        f"/api/v1/tasks/{task_id}",
        json={"status": "In Progress", "priority": "Medium"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "In Progress"
    assert patch_resp.json()["priority"] == "Medium"

    # Complete task
    complete_resp = client.post(f"/api/v1/tasks/{task_id}/complete")
    assert complete_resp.status_code == 200
    assert complete_resp.json()["status"] == "Completed"

    # Delete task
    del_resp = client.delete(f"/api/v1/tasks/{task_id}")
    assert del_resp.status_code == 204
    assert client.get(f"/api/v1/tasks/{task_id}").status_code == 404


def test_dashboard_summary_and_demo_seed(client: TestClient) -> None:
    seed_resp = client.post("/api/v1/tasks/seed-demo")
    assert seed_resp.status_code == 201
    assert seed_resp.json()["seeded_count"] == 6

    # Second seed call is idempotent
    second_seed = client.post("/api/v1/tasks/seed-demo")
    assert second_seed.status_code == 201
    assert second_seed.json()["seeded_count"] == 0

    dash_resp = client.get("/api/v1/dashboard")
    assert dash_resp.status_code == 200
    dash = dash_resp.json()
    assert dash["pending_count"] == 5
    assert dash["overdue_count"] == 1
    assert dash["completed_count"] == 1
    assert len(dash["weekly_productivity"]) == 7
    assert len(dash["urgent_tasks"]) >= 1


def test_user_profile_and_integrations_endpoints(client: TestClient) -> None:
    get_resp = client.get("/api/v1/users/me")
    assert get_resp.status_code == 200
    assert get_resp.json()["timezone"] == "Asia/Kolkata"

    put_resp = client.put(
        "/api/v1/users/me",
        json={"name": "Aarav", "timezone": "UTC"},
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["name"] == "Aarav"
    assert put_resp.json()["timezone"] == "UTC"

    int_resp = client.get("/api/v1/integrations")
    assert int_resp.status_code == 200
    providers = [item["provider"] for item in int_resp.json()]
    assert providers == ["gmail", "google_classroom"]


def test_active_pipeline_endpoints_return_200(client: TestClient) -> None:
    doc_status = client.get("/api/v1/documents/status")
    assert doc_status.status_code == 200
    assert doc_status.json()["status"] == "active"

    notif_sync = client.post("/api/v1/notifications/sync-all", json={})
    assert notif_sync.status_code == 200
    assert "scheduled_count" in notif_sync.json()
