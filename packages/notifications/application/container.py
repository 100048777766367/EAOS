"""Notification Dependency Injection Container."""

from __future__ import annotations

from packages.notifications.adapters.in_memory_repo import (
    InMemoryNotificationRepository,
)
from packages.notifications.adapters.mock_sender import (
    ConsoleNotificationSender,
)
from packages.notifications.application.use_cases import (
    GetNotificationUseCase,
    ListNotificationsUseCase,
    SendNotificationUseCase,
)
from packages.notifications.ports.repository import NotificationRepository
from packages.notifications.ports.sender import NotificationSenderPort


class NotificationContainer:
    """Wires ports, adapters, and use cases for the notification package."""

    def __init__(
        self,
        repository: NotificationRepository | None = None,
        sender: NotificationSenderPort | None = None,
    ) -> None:
        self.repository = repository or InMemoryNotificationRepository()
        self.sender = sender or ConsoleNotificationSender()

        self.send_notification = SendNotificationUseCase(
            self.repository,
            self.sender,
        )
        self.get_notification = GetNotificationUseCase(self.repository)
        self.list_notifications = ListNotificationsUseCase(self.repository)
