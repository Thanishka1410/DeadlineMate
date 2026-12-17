"""User, integration, notification, and processed source domain entities."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class UserEntity:
    id: str
    name: str
    email: str
    timezone: str
    created_at: str


@dataclass
class IntegrationEntity:
    id: str
    provider: str
    connection_status: str
    last_sync_at: Optional[str]
    credential_reference: Optional[str]


@dataclass
class NotificationEntity:
    id: str
    task_id: str
    scheduled_at: str
    notification_type: str
    delivery_status: str


@dataclass
class ProcessedSourceEntity:
    id: str
    provider: str
    source_id: str
    processed_at: str
    content_fingerprint: str
