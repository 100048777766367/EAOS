"""Zero-Trust Vault ephemeral secret token generator for EAOS."""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel, ConfigDict


class EphemeralVaultToken(BaseModel):
    """Value object representing an ephemeral Vault secret token."""

    model_config = ConfigDict(frozen=True)

    token_id: str
    secret_path: str
    lease_duration_sec: int
    status: str
    token_signature: str = ""
    issued_at: str = ""
    expires_at: str = ""


class VaultEphemeralSigner:
    """Signer issuing dynamic time-bound access tokens for secrets."""

    def __init__(self, signing_key: bytes | str | None = None) -> None:
        if signing_key is None:
            self._signing_key = secrets.token_bytes(32)
        elif isinstance(signing_key, str):
            self._signing_key = signing_key.encode("utf-8")
        else:
            self._signing_key = signing_key
        self._leases: dict[str, EphemeralVaultToken] = {}
        self._revoked: set[str] = set()

    def _sign_token(
        self,
        *,
        token_id: str,
        secret_path: str,
        lease_duration_sec: int,
        issued_at: str,
        expires_at: str,
    ) -> str:
        """Compute canonical HMAC-SHA256 signature binding all lease metadata."""
        mac = hmac.new(self._signing_key, digestmod=hashlib.sha256)
        for part in (
            b"EAOS-VAULT-LEASE-V1",
            token_id.encode("utf-8"),
            secret_path.encode("utf-8"),
            str(lease_duration_sec).encode("ascii"),
            issued_at.encode("ascii"),
            expires_at.encode("ascii"),
        ):
            mac.update(len(part).to_bytes(4, "big"))
            mac.update(part)
        return mac.hexdigest()

    def generate_ephemeral_token(
        self,
        secret_path: str,
        ttl_sec: int = 3600,
    ) -> EphemeralVaultToken:
        """Generate a signed, time-limited dynamic lease token for a secret path."""
        issued_dt = datetime.now(UTC)
        expires_dt = issued_dt + timedelta(seconds=ttl_sec)
        issued_at = issued_dt.isoformat()
        expires_at = expires_dt.isoformat()
        token_id = f"vtok_{secrets.token_hex(12)}"

        signature = self._sign_token(
            token_id=token_id,
            secret_path=secret_path,
            lease_duration_sec=ttl_sec,
            issued_at=issued_at,
            expires_at=expires_at,
        )
        token = EphemeralVaultToken(
            token_id=token_id,
            secret_path=secret_path,
            lease_duration_sec=ttl_sec,
            status="ACTIVE",
            token_signature=signature,
            issued_at=issued_at,
            expires_at=expires_at,
        )
        self._leases[token_id] = token
        return token

    def verify_token(
        self,
        token_id: str,
        *,
        token_signature: str | None = None,
        now: datetime | None = None,
    ) -> bool:
        """Verify token existence, revocation status, HMAC signature, and TTL expiry."""
        token = self._leases.get(token_id)
        if token is None:
            return False
        if token_id in self._revoked or token.status != "ACTIVE":
            return False
        if not token.token_signature or not token.issued_at or not token.expires_at:
            return False

        expected_signature = self._sign_token(
            token_id=token.token_id,
            secret_path=token.secret_path,
            lease_duration_sec=token.lease_duration_sec,
            issued_at=token.issued_at,
            expires_at=token.expires_at,
        )
        if not hmac.compare_digest(expected_signature, token.token_signature):
            return False
        if token_signature is not None and not hmac.compare_digest(
            expected_signature,
            token_signature,
        ):
            return False

        try:
            expires_dt = datetime.fromisoformat(token.expires_at)
        except ValueError:
            return False
        if expires_dt.tzinfo is None:
            expires_dt = expires_dt.replace(tzinfo=UTC)

        current_time = now if now is not None else datetime.now(UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)

        return current_time < expires_dt

    def revoke_token(self, token_id: str) -> bool:
        """Revoke an active lease token by ID. Returns True if newly revoked."""
        token = self._leases.get(token_id)
        if token is None or token_id in self._revoked:
            return False
        self._revoked.add(token_id)
        self._leases[token_id] = token.model_copy(update={"status": "REVOKED"})
        return True

    def get_token(self, token_id: str) -> EphemeralVaultToken | None:
        """Retrieve a tracked lease token snapshot by ID."""
        return self._leases.get(token_id)
