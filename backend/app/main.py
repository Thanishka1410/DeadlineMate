"""FastAPI application entry point for DeadlineMate AI."""

from contextlib import asynccontextmanager
import logging
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    ai,
    assistant,
    classroom,
    dashboard,
    documents,
    gmail,
    health,
    notifications,
    tasks,
    users,
)
from app.config import Settings, get_settings
from app.database.connection import DatabaseConnectionManager
from app.database.migrations import run_migrations
from app.utils.logging_config import setup_logging

logger = logging.getLogger(__name__)


def create_app(custom_settings: Optional[Settings] = None) -> FastAPI:
    """Create and configure a FastAPI application instance."""
    settings = custom_settings or get_settings()
    setup_logging(settings.log_level)

    db_manager = DatabaseConnectionManager(settings.resolved_database_path)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        logger.info("Initializing %s (%s)", settings.app_name, settings.app_env)
        run_migrations(db_manager, default_timezone=settings.default_timezone)
        yield
        logger.info("Shutting down %s", settings.app_name)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="AI-Powered Academic Deadline Detection and Management System",
        lifespan=lifespan,
    )

    app.state.settings = settings
    app.state.db_manager = db_manager

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(dashboard.router)
    app.include_router(tasks.router)
    app.include_router(users.router)
    app.include_router(ai.router)
    app.include_router(documents.router)
    app.include_router(gmail.router)
    app.include_router(classroom.router)
    app.include_router(assistant.router)
    app.include_router(notifications.router)

    return app


app = create_app()
