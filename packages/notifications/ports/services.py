"""
Service ports for notifications
"""

from .domain.models import Notification


class NotificationService:
    """Notification service port"""

    def send_notification(self, notification: Notification) -> None:
        """Send a notification"""
        raise NotImplementedError
