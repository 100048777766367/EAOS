"""
Repository ports for notifications
"""

from .domain.models import Notification


class NotificationRepository:
    """Notification repository port"""

    def get_notifications(self) -> list[Notification]:
        """Get all notifications"""
        raise NotImplementedError

    def create_notification(self, title: str, content: str) -> Notification:
        """Create a new notification"""
        raise NotImplementedError
