"""In-Memory User Repository Adapter."""

from __future__ import annotations

from packages.identity.domain.models import User


class InMemoryUserRepository:
    def __init__(self) -> None:
        self._storage_by_id: dict[str, User] = {}
        self._storage_by_username: dict[str, User] = {}

    def save(self, user: User) -> User:
        self._storage_by_id[user.id] = user
        self._storage_by_username[user.username] = user
        return user

    def get_by_id(self, user_id: str) -> User | None:
        return self._storage_by_id.get(user_id)

    def get_by_username(self, username: str) -> User | None:
        return self._storage_by_username.get(username)

    def list_all(self) -> list[User]:
        return list(self._storage_by_id.values())
