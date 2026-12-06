"""Cryptographic Password Hasher using Python 3.14+ standard PBKDF2-HMAC-SHA256."""

from __future__ import annotations

import hashlib
import hmac
import secrets


class PBKDF2PasswordHasher:
    """Zero-dependency NIST-compliant password hasher."""

    def __init__(self, iterations: int = 100_000) -> None:
        self._iterations = iterations

    def hash_password(self, password: str) -> str:
        salt = secrets.token_hex(16)
        key = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            self._iterations,
        )
        return f"pbkdf2_sha256${self._iterations}${salt}${key.hex()}"

    def verify_password(self, password: str, hashed: str) -> bool:
        try:
            parts = hashed.split("$")
            if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
                return False
            iterations = int(parts[1])
            salt = parts[2]
            stored_key = bytes.fromhex(parts[3])

            computed_key = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                salt.encode("utf-8"),
                iterations,
            )
            return hmac.compare_digest(stored_key, computed_key)
        except Exception:
            return False
