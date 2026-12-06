"""EAOS Identity Capability Package — Public API."""

from __future__ import annotations

from packages.identity.application.container import IdentityContainer
from packages.identity.composition import create_identity_container
from packages.identity.domain.exceptions import (
    ForbiddenError,
    IdentityDomainError,
    InvalidCredentialsError,
    UnauthorizedError,
    UserAlreadyExistsError,
    UserNotFoundError,
)
from packages.identity.domain.models import Permission, Role, TokenPayload, User
from packages.identity.ports.hasher import PasswordHasher
from packages.identity.ports.repository import UserRepository
from packages.identity.ports.token_service import TokenService

__all__ = [
    "ForbiddenError",
    "IdentityContainer",
    "IdentityDomainError",
    "InvalidCredentialsError",
    "PasswordHasher",
    "Permission",
    "Role",
    "TokenPayload",
    "TokenService",
    "UnauthorizedError",
    "User",
    "UserAlreadyExistsError",
    "UserNotFoundError",
    "UserRepository",
    "create_identity_container",
]
