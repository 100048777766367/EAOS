"""Notification Domain Exceptions."""

from __future__ import annotations


class NotificationDomainError(Exception):
    """Base exception for notification domain errors."""


class NotificationNotFoundError(NotificationDomainError):
    """Raised when a requested notification is not found."""


class NotificationDeliveryError(NotificationDomainError):
    """Raised when notification transmission fails."""
