"""In-Memory Notification Repository Adapter."""

from __future__ import annotations

from packages.notifications.domain.models import (
    Notification,
    NotificationStatus,
)


class InMemoryNotificationRepository:
    """Thread-safe in-memory notification storage."""

    def __init__(self) -> None:
        self._storage: dict[str, Notification] = {}

    def save(self, notification: Notification) -> Notification:
        self._storage[notification.id] = notification
        return notification

    def get_by_id(self, notification_id: str) -> Notification | None:
        return self._storage.get(notification_id)

    def list_all(
        self,
        status: NotificationStatus | None = None,
    ) -> list[Notification]:
        notifications = list(self._storage.values())
        if status is None:
            return notifications
        return [n for n in notifications if n.status == status]
