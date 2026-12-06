"""Identity Application Use Cases."""

from __future__ import annotations

from packages.identity.domain.exceptions import (
    ForbiddenError,
    InvalidCredentialsError,
    UserAlreadyExistsError,
    UserNotFoundError,
)
from packages.identity.domain.models import Permission, Role, TokenPayload, User
from packages.identity.ports.hasher import PasswordHasher
from packages.identity.ports.repository import UserRepository
from packages.identity.ports.token_service import TokenService


class RegisterUserUseCase:
    def __init__(self, repository: UserRepository, hasher: PasswordHasher) -> None:
        self._repo = repository
        self._hasher = hasher

    def execute(self, username: str, password: str, role: Role = Role.VIEWER) -> User:
        if self._repo.get_by_username(username) is not None:
            raise UserAlreadyExistsError(f"Username '{username}' is already registered.")

        hashed = self._hasher.hash_password(password)
        user = User(username=username, password_hash=hashed, role=role)
        return self._repo.save(user)


class LoginUseCase:
    def __init__(
        self,
        repository: UserRepository,
        hasher: PasswordHasher,
        token_service: TokenService,
    ) -> None:
        self._repo = repository
        self._hasher = hasher
        self._token_service = token_service

    def execute(self, username: str, password: str) -> tuple[User, str]:
        user = self._repo.get_by_username(username)
        if user is None or not self._hasher.verify_password(password, user.password_hash):
            raise InvalidCredentialsError("Invalid username or password.")

        token = self._token_service.create_access_token(user)
        return user, token


class AuthenticateUseCase:
    def __init__(self, repository: UserRepository, token_service: TokenService) -> None:
        self._repo = repository
        self._token_service = token_service

    def execute(self, token_str: str) -> User:
        payload: TokenPayload = self._token_service.verify_token(token_str)
        user = self._repo.get_by_id(payload.user_id)
        if user is None or not user.is_active:
            raise UserNotFoundError("Authenticated user no longer exists or is inactive.")
        return user


class AuthorizePermissionUseCase:
    def execute(self, user: User, permission: Permission) -> None:
        if not user.has_permission(permission):
            raise ForbiddenError(
                f"User '{user.username}' with role '{user.role.value}' lacks '{permission.value}'."
            )
