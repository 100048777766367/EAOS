"""Identity Domain Exceptions."""

from __future__ import annotations


class IdentityDomainError(Exception):
    """Base exception for identity domain."""


class UserAlreadyExistsError(IdentityDomainError):
    """Raised when registering an existing username."""


class UserNotFoundError(IdentityDomainError):
    """Raised when user account is not found."""


class InvalidCredentialsError(IdentityDomainError):
    """Raised on invalid username or password."""


class UnauthorizedError(IdentityDomainError):
    """Raised when authentication token is missing or invalid."""


class ForbiddenError(IdentityDomainError):
    """Raised when user lacks required RBAC permissions."""
