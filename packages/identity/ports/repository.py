"""User Repository Port."""

from __future__ import annotations

from typing import Protocol

from packages.identity.domain.models import User


class UserRepository(Protocol):
    def save(self, user: User) -> User: ...
    def get_by_id(self, user_id: str) -> User | None: ...
    def get_by_username(self, username: str) -> User | None: ...
    def list_all(self) -> list[User]: ...
