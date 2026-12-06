"""Identity Application Dependency Injection Container (Port-only)."""

from __future__ import annotations

from packages.identity.application.use_cases import (
    AuthenticateUseCase,
    AuthorizePermissionUseCase,
    LoginUseCase,
    RegisterUserUseCase,
)
from packages.identity.ports.hasher import PasswordHasher
from packages.identity.ports.repository import UserRepository
from packages.identity.ports.token_service import TokenService

__all__ = ["IdentityContainer"]


class IdentityContainer:
    """Pure application-layer container depending exclusively on Ports."""

    def __init__(
        self,
        repository: UserRepository,
        hasher: PasswordHasher,
        token_service: TokenService,
    ) -> None:
        self.repository = repository
        self.hasher = hasher
        self.token_service = token_service

        self.register_user = RegisterUserUseCase(self.repository, self.hasher)
        self.login = LoginUseCase(self.repository, self.hasher, self.token_service)
        self.authenticate = AuthenticateUseCase(self.repository, self.token_service)
        self.authorize = AuthorizePermissionUseCase()
