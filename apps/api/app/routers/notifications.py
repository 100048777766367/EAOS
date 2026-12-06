"""FastAPI Router for Notifications Capability."""

from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict

from apps.api.app.container import notification_container
from packages.notifications.domain.exceptions import NotificationNotFoundError
from packages.notifications.domain.models import NotificationChannel, NotificationStatus

router = APIRouter(prefix="/v1/notifications", tags=["Notifications Capability"])


class SendNotificationRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    recipient: str
    title: str
    content: str
    channel: NotificationChannel = NotificationChannel.IN_APP


@router.post("/send", status_code=status.HTTP_201_CREATED)
async def send_notification(payload: SendNotificationRequest) -> dict[str, Any]:
    """Dispatch and record a notification."""
    notif = notification_container.send_notification.execute(
        recipient=payload.recipient,
        title=payload.title,
        content=payload.content,
        channel=payload.channel,
    )
    return {
        "status": "SUCCESS",
        "notification_id": notif.id,
        "recipient": notif.recipient,
        "delivery_status": notif.status.value,
        "sent_at": notif.sent_at.isoformat() if notif.sent_at else None,
    }


@router.get("/{notification_id}")
async def get_notification(notification_id: str) -> dict[str, Any]:
    """Retrieve notification status by ID."""
    try:
        notif = notification_container.get_notification.execute(notification_id)
        return {
            "id": notif.id,
            "recipient": notif.recipient,
            "title": notif.title,
            "content": notif.content,
            "channel": notif.channel.value,
            "status": notif.status.value,
            "created_at": notif.created_at.isoformat(),
        }
    except NotificationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("")
async def list_notifications(
    status_filter: NotificationStatus | None = None,
) -> list[dict[str, Any]]:
    """List all notifications."""
    notifs = notification_container.list_notifications.execute(status=status_filter)
    return [
        {
            "id": n.id,
            "recipient": n.recipient,
            "title": n.title,
            "channel": n.channel.value,
            "status": n.status.value,
        }
        for n in notifs
    ]
