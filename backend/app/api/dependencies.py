"""FastAPI dependency wiring for repositories and services."""

from fastapi import Request

from app.config import Settings, get_settings
from app.database.connection import DatabaseConnectionManager
from app.database.repository import (
    ExtractionReviewRepository,
    IntegrationRepository,
    NotificationRepository,
    ProcessedSourceRepository,
    SQLiteExtractionReviewRepository,
    SQLiteIntegrationRepository,
    SQLiteNotificationRepository,
    SQLiteProcessedSourceRepository,
    SQLiteTaskRepository,
    SQLiteUserRepository,
    TaskRepository,
    UserRepository,
)
from app.services.assistant_service import AssistantService
from app.services.classroom_service import ClassroomService
from app.services.document_service import DocumentService
from app.services.duplicate_service import DuplicateService
from app.services.extraction_service import ExtractionService
from app.services.gemini_service import GeminiService
from app.services.gmail_service import GmailService
from app.services.notification_service import NotificationService
from app.services.task_service import TaskService


def get_db_manager(request: Request) -> DatabaseConnectionManager:
    return request.app.state.db_manager


def get_task_repository(request: Request) -> TaskRepository:
    return SQLiteTaskRepository(get_db_manager(request))


def get_user_repository(request: Request) -> UserRepository:
    return SQLiteUserRepository(get_db_manager(request))


def get_integration_repository(request: Request) -> IntegrationRepository:
    return SQLiteIntegrationRepository(get_db_manager(request))


def get_notification_repository(request: Request) -> NotificationRepository:
    return SQLiteNotificationRepository(get_db_manager(request))


def get_processed_source_repository(request: Request) -> ProcessedSourceRepository:
    return SQLiteProcessedSourceRepository(get_db_manager(request))


def get_review_repository(request: Request) -> ExtractionReviewRepository:
    return SQLiteExtractionReviewRepository(get_db_manager(request))


def get_notification_service(request: Request) -> NotificationService:
    settings: Settings = getattr(request.app.state, "settings", get_settings())
    return NotificationService(
        task_repo=get_task_repository(request),
        notification_repo=get_notification_repository(request),
        user_repo=get_user_repository(request),
        default_timezone=settings.default_timezone,
    )


def get_task_service(request: Request) -> TaskService:
    settings: Settings = getattr(request.app.state, "settings", get_settings())
    return TaskService(
        task_repo=get_task_repository(request),
        user_repo=get_user_repository(request),
        default_timezone=settings.default_timezone,
    )


def get_duplicate_service(request: Request) -> DuplicateService:
    return DuplicateService(task_repo=get_task_repository(request))


def get_extraction_service(request: Request) -> ExtractionService:
    settings: Settings = getattr(request.app.state, "settings", get_settings())
    return ExtractionService(
        settings=settings,
        gemini_service=GeminiService(settings),
        task_service=get_task_service(request),
        review_repo=get_review_repository(request),
    )


def get_document_service(request: Request) -> DocumentService:
    settings: Settings = getattr(request.app.state, "settings", get_settings())
    return DocumentService(
        settings=settings,
        extraction_service=get_extraction_service(request),
    )


def get_gmail_service(request: Request) -> GmailService:
    settings: Settings = getattr(request.app.state, "settings", get_settings())
    return GmailService(
        settings=settings,
        integration_repo=get_integration_repository(request),
        processed_repo=get_processed_source_repository(request),
        task_repo=get_task_repository(request),
        extraction_service=get_extraction_service(request),
        duplicate_service=get_duplicate_service(request),
    )


def get_classroom_service(request: Request) -> ClassroomService:
    settings: Settings = getattr(request.app.state, "settings", get_settings())
    return ClassroomService(
        settings=settings,
        integration_repo=get_integration_repository(request),
        task_repo=get_task_repository(request),
        task_service=get_task_service(request),
        duplicate_service=get_duplicate_service(request),
    )


def get_assistant_service(request: Request) -> AssistantService:
    settings: Settings = getattr(request.app.state, "settings", get_settings())
    return AssistantService(
        settings=settings,
        task_repo=get_task_repository(request),
        user_repo=get_user_repository(request),
        task_service=get_task_service(request),
    )
