"""Composition Root for EAOS Identity Package.

Wires concrete adapters into the pure Application IdentityContainer at the package boundary.
"""

from __future__ import annotations

from packages.identity.adapters.crypto_hasher import PBKDF2PasswordHasher
from packages.identity.adapters.in_memory_repo import InMemoryUserRepository
from packages.identity.adapters.jwt_token_service import HMACJWTService
from packages.identity.application.container import IdentityContainer
from packages.identity.ports.hasher import PasswordHasher
from packages.identity.ports.repository import UserRepository
from packages.identity.ports.token_service import TokenService

__all__ = ["create_identity_container"]


def create_identity_container(
    repository: UserRepository | None = None,
    hasher: PasswordHasher | None = None,
    token_service: TokenService | None = None,
    *,
    jwt_secret: str | None = None,
) -> IdentityContainer:
    """Assemble IdentityContainer with default concrete adapters when omitted."""
    return IdentityContainer(
        repository=repository or InMemoryUserRepository(),
        hasher=hasher or PBKDF2PasswordHasher(),
        token_service=token_service or HMACJWTService(secret_key=jwt_secret),
    )
