"""Notification Repository Port (Interface)."""

from __future__ import annotations

from typing import Protocol

from packages.notifications.domain.models import (
    Notification,
    NotificationStatus,
)


class NotificationRepository(Protocol):
    """Outbound port for persisting and retrieving notifications."""

    def save(self, notification: Notification) -> Notification: ...

    def get_by_id(self, notification_id: str) -> Notification | None: ...

    def list_all(
        self,
        status: NotificationStatus | None = None,
    ) -> list[Notification]: ...
