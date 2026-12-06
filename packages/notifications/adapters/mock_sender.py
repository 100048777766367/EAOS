"""Mock Notification Sender Adapter."""

from __future__ import annotations

from packages.notifications.domain.models import Notification


class ConsoleNotificationSender:
    """Mock notification delivery adapter that logs messages."""

    def send(self, notification: Notification) -> bool:
        return True
