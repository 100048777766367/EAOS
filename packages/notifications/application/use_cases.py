"""Notification Application Use Cases."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

from packages.notifications.domain.exceptions import (
    NotificationDeliveryError,
    NotificationNotFoundError,
)
from packages.notifications.domain.models import (
    Notification,
    NotificationChannel,
    NotificationStatus,
)
from packages.notifications.ports.repository import NotificationRepository
from packages.notifications.ports.sender import NotificationSenderPort


class SendNotificationUseCase:
    """Use case to create, dispatch and record notifications."""

    def __init__(
        self,
        repository: NotificationRepository,
        sender: NotificationSenderPort,
    ) -> None:
        self._repository = repository
        self._sender = sender

    def execute(
        self,
        recipient: str,
        title: str,
        content: str,
        channel: NotificationChannel = NotificationChannel.IN_APP,
    ) -> Notification:
        notification = Notification(
            recipient=recipient,
            title=title,
            content=content,
            channel=channel,
        )
        self._repository.save(notification)

        success = self._sender.send(notification)
        if success:
            updated = replace(
                notification,
                status=NotificationStatus.SENT,
                sent_at=datetime.now(UTC),
            )
        else:
            updated = replace(
                notification,
                status=NotificationStatus.FAILED,
            )
            self._repository.save(updated)
            raise NotificationDeliveryError(f"Failed to deliver notification {notification.id}")

        return self._repository.save(updated)


class GetNotificationUseCase:
    """Use case to fetch notification status by ID."""

    def __init__(self, repository: NotificationRepository) -> None:
        self._repository = repository

    def execute(self, notification_id: str) -> Notification:
        notification = self._repository.get_by_id(notification_id)
        if notification is None:
            raise NotificationNotFoundError(f"Notification {notification_id} not found.")
        return notification


class ListNotificationsUseCase:
    """Use case to query notifications with optional status filter."""

    def __init__(self, repository: NotificationRepository) -> None:
        self._repository = repository

    def execute(
        self,
        status: NotificationStatus | None = None,
    ) -> list[Notification]:
        return self._repository.list_all(status=status)
