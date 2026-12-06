"""
Use cases for notifications
"""

from .models import Notification


class NotificationUseCases:
    """Notification use cases"""

    def get_notifications(self) -> list[Notification]:
        """Get all notifications"""
        # TO DO: implement repository
        pass

    def create_notification(self, title: str, content: str) -> Notification:
        """Create a new notification"""
        # TO DO: implement repository
        pass
