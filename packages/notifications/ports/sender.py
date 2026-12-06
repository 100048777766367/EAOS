"""Notification Sender Port (Interface)."""

from __future__ import annotations

from typing import Protocol

from packages.notifications.domain.models import Notification


class NotificationSenderPort(Protocol):
    """Outbound port for delivering messages across channels."""

    def send(self, notification: Notification) -> bool: ...
