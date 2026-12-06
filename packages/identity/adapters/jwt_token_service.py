"""Zero-dependency HMAC-SHA256 JWT Token Service."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
from datetime import UTC, datetime, timedelta

from packages.identity.domain.exceptions import UnauthorizedError
from packages.identity.domain.models import Role, TokenPayload, User

logger = logging.getLogger("eaos.identity.jwt")


class HMACJWTService:
    """RFC 7519 compliant HMAC-SHA256 JWT Generator and Verifier."""

    def __init__(self, secret_key: str | None = None) -> None:
        resolved_secret = secret_key or os.getenv("EAOS_JWT_SECRET")
        if not resolved_secret:
            if os.getenv("EAOS_ENV", "development").lower() == "production":
                raise ValueError(
                    "EAOS_JWT_SECRET environment variable must be set in production."
                )
            logger.warning(
                "EAOS_JWT_SECRET is not configured; using an ephemeral development secret."
            )
            resolved_secret = secrets.token_hex(32)
        self._secret = resolved_secret.encode("utf-8")

    def _b64_encode(self, data: bytes) -> str:
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

    def _b64_decode(self, string: str) -> bytes:
        rem = len(string) % 4
        if rem > 0:
            string += "=" * (4 - rem)
        return base64.urlsafe_b64decode(string.encode("ascii"))

    def create_access_token(self, user: User, ttl_minutes: int = 60) -> str:
        now = datetime.now(UTC)
        exp = now + timedelta(minutes=ttl_minutes)

        header = {"alg": "HS256", "typ": "JWT"}
        payload = {
            "sub": user.id,
            "username": user.username,
            "role": user.role.value,
            "iat": int(now.timestamp()),
            "exp": int(exp.timestamp()),
        }

        h_b64 = self._b64_encode(json.dumps(header).encode("utf-8"))
        p_b64 = self._b64_encode(json.dumps(payload).encode("utf-8"))
        msg = f"{h_b64}.{p_b64}".encode()

        sig = hmac.new(self._secret, msg, hashlib.sha256).digest()
        s_b64 = self._b64_encode(sig)

        return f"{h_b64}.{p_b64}.{s_b64}"

    def verify_token(self, token_str: str) -> TokenPayload:
        parts = token_str.strip().split(".")
        if len(parts) != 3:
            raise UnauthorizedError("Malformed JWT token string.")

        h_b64, p_b64, s_b64 = parts
        msg = f"{h_b64}.{p_b64}".encode()
        expected_sig = hmac.new(self._secret, msg, hashlib.sha256).digest()
        provided_sig = self._b64_decode(s_b64)

        if not hmac.compare_digest(expected_sig, provided_sig):
            raise UnauthorizedError("Invalid JWT token signature.")

        try:
            payload_dict = json.loads(self._b64_decode(p_b64).decode("utf-8"))
            exp = datetime.fromtimestamp(payload_dict["exp"], UTC)
            if datetime.now(UTC) > exp:
                raise UnauthorizedError("JWT token has expired.")

            return TokenPayload(
                user_id=payload_dict["sub"],
                username=payload_dict["username"],
                role=Role(payload_dict["role"]),
                expires_at=exp,
            )
        except UnauthorizedError:
            raise
        except Exception as exc:
            raise UnauthorizedError(f"Failed to decode token payload: {exc}") from exc
