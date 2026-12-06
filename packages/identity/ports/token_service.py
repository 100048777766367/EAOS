"""Token Service Port."""

from __future__ import annotations

from typing import Protocol

from packages.identity.domain.models import TokenPayload, User


class TokenService(Protocol):
    def create_access_token(self, user: User, ttl_minutes: int = 60) -> str: ...
    def verify_token(self, token_str: str) -> TokenPayload: ...
