"""Pytest fixtures providing isolated temporary SQLite databases and TestClient."""

from pathlib import Path
from typing import Iterator

from fastapi.testclient import TestClient
import pytest

from app.config import Settings
from app.database.connection import DatabaseConnectionManager
from app.database.migrations import run_migrations
from app.main import create_app


@pytest.fixture()
def temp_db_path(tmp_path: Path) -> Path:
    return tmp_path / "test_deadlinemate.db"


@pytest.fixture()
def db_manager(temp_db_path: Path) -> DatabaseConnectionManager:
    manager = DatabaseConnectionManager(temp_db_path)
    run_migrations(manager, default_timezone="Asia/Kolkata")
    return manager


@pytest.fixture()
def client(temp_db_path: Path) -> Iterator[TestClient]:
    test_settings = Settings(
        database_path=str(temp_db_path),
        app_env="testing",
        default_timezone="Asia/Kolkata",
        gemini_api_key="",
    )
    app = create_app(custom_settings=test_settings)
    with TestClient(app) as test_client:
        yield test_client
