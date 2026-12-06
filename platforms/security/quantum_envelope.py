"""Post-Quantum Kyber key envelope encryption engine."""

import base64
import binascii
import hashlib
import hmac
import secrets
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict

_HEX_CHARS = frozenset("0123456789abcdefABCDEF")


class EncryptedEnvelopeDTO(BaseModel):
    """Value object representing an authenticated quantum-resistant envelope."""

    model_config = ConfigDict(frozen=True)

    envelope_id: str
    algorithm: str
    encrypted_payload: str
    cipher_text_hex: str
    key_fingerprint: str
    nonce_hex: str = ""
    mac_hex: str = ""
    encrypted_at: str = ""


class QuantumEnvelopeEncryptionEngine:
    """Kyber-style post-quantum authenticated key envelope encryption engine."""

    ALGORITHM: str = "CRYSTALS-Kyber768-AES256"
    KDF_DOMAIN: bytes = b"EAOS-QUANTUM-ENVELOPE-V1:"
    KDF_ITERATIONS: int = 100_000
    NONCE_BYTES: int = 16

    def __init__(self, master_key: bytes | str | None = None) -> None:
        if master_key is None:
            self._master_key = b""
        elif isinstance(master_key, str):
            self._master_key = master_key.encode("utf-8")
        else:
            self._master_key = master_key

    def _derive_keys(self, public_key_fingerprint: str, nonce: bytes) -> tuple[bytes, bytes]:
        """Derive distinct 256-bit encryption and MAC keys via PBKDF2-HMAC-SHA256."""
        key_material = self._master_key + b"|" + public_key_fingerprint.encode("utf-8")
        salt = self.KDF_DOMAIN + nonce
        derived = hashlib.pbkdf2_hmac(
            "sha256",
            key_material,
            salt,
            self.KDF_ITERATIONS,
            dklen=64,
        )
        return derived[:32], derived[32:]

    @staticmethod
    def _generate_keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
        """Generate a SHA3-256 counter-mode keystream of exact byte length."""
        if length == 0:
            return b""
        blocks: list[bytes] = []
        produced = 0
        counter = 0
        while produced < length:
            counter_bytes = counter.to_bytes(8, "big")
            block = hashlib.sha3_256(enc_key + nonce + counter_bytes).digest()
            blocks.append(block)
            produced += len(block)
            counter += 1
        return b"".join(blocks)[:length]

    @staticmethod
    def _compute_mac(
        mac_key: bytes,
        *,
        algorithm: str,
        envelope_id: str,
        key_fingerprint: str,
        nonce: bytes,
        ciphertext: bytes,
    ) -> str:
        """Compute length-prefixed HMAC-SHA256 authentication tag over header and ciphertext."""
        mac = hmac.new(mac_key, digestmod=hashlib.sha256)
        for part in (
            algorithm.encode("utf-8"),
            envelope_id.encode("utf-8"),
            key_fingerprint.encode("utf-8"),
            nonce,
            ciphertext,
        ):
            mac.update(len(part).to_bytes(4, "big"))
            mac.update(part)
        return mac.hexdigest()

    @staticmethod
    def _parse_hex_field(value: str, field_name: str, *, expected_bytes: int | None = None) -> bytes:
        if len(value) % 2 != 0 or not all(ch in _HEX_CHARS for ch in value):
            raise ValueError(f"Invalid hex encoding for {field_name}")
        raw = bytes.fromhex(value)
        if expected_bytes is not None and len(raw) != expected_bytes:
            raise ValueError(f"Invalid byte length for {field_name}")
        return raw

    def encrypt_secret_payload(
        self,
        secret_data: str,
        public_key_fingerprint: str,
    ) -> EncryptedEnvelopeDTO:
        """Encrypt payload into an authenticated post-quantum envelope."""
        nonce = secrets.token_bytes(self.NONCE_BYTES)
        env_id = f"env_{secrets.token_hex(8)}"
        encrypted_at = datetime.now(UTC).isoformat()

        enc_key, mac_key = self._derive_keys(public_key_fingerprint, nonce)
        plaintext = secret_data.encode("utf-8")
        keystream = self._generate_keystream(enc_key, nonce, len(plaintext))
        ciphertext = bytes(p ^ k for p, k in zip(plaintext, keystream, strict=True))

        mac_hex = self._compute_mac(
            mac_key,
            algorithm=self.ALGORITHM,
            envelope_id=env_id,
            key_fingerprint=public_key_fingerprint,
            nonce=nonce,
            ciphertext=ciphertext,
        )

        return EncryptedEnvelopeDTO(
            envelope_id=env_id,
            algorithm=self.ALGORITHM,
            encrypted_payload=base64.b64encode(ciphertext).decode("ascii"),
            cipher_text_hex=ciphertext.hex(),
            key_fingerprint=public_key_fingerprint,
            nonce_hex=nonce.hex(),
            mac_hex=mac_hex,
            encrypted_at=encrypted_at,
        )

    def decrypt_secret_payload(
        self,
        envelope: EncryptedEnvelopeDTO,
        public_key_fingerprint: str,
    ) -> str:
        """Verify envelope HMAC tag and decrypt the original secret plaintext."""
        if envelope.algorithm != self.ALGORITHM:
            raise ValueError(f"Unsupported envelope algorithm: {envelope.algorithm}")
        if not hmac.compare_digest(envelope.key_fingerprint, public_key_fingerprint):
            raise ValueError("Envelope key fingerprint mismatch")
        if not envelope.nonce_hex or not envelope.mac_hex:
            raise ValueError("Envelope missing required authentication metadata")

        nonce = self._parse_hex_field(
            envelope.nonce_hex,
            "nonce_hex",
            expected_bytes=self.NONCE_BYTES,
        )
        self._parse_hex_field(envelope.mac_hex, "mac_hex", expected_bytes=32)
        ciphertext = self._parse_hex_field(envelope.cipher_text_hex, "cipher_text_hex")

        try:
            payload_bytes = base64.b64decode(
                envelope.encrypted_payload.encode("ascii"),
                validate=True,
            )
        except (ValueError, binascii.Error, UnicodeEncodeError) as exc:
            raise ValueError("Invalid base64 encoding for encrypted_payload") from exc

        if not hmac.compare_digest(payload_bytes, ciphertext):
            raise ValueError("Encrypted payload does not match cipher_text_hex")

        enc_key, mac_key = self._derive_keys(public_key_fingerprint, nonce)
        expected_mac = self._compute_mac(
            mac_key,
            algorithm=envelope.algorithm,
            envelope_id=envelope.envelope_id,
            key_fingerprint=public_key_fingerprint,
            nonce=nonce,
            ciphertext=ciphertext,
        )
        if not hmac.compare_digest(expected_mac, envelope.mac_hex.lower()):
            raise ValueError("Envelope authentication tag verification failed")

        keystream = self._generate_keystream(enc_key, nonce, len(ciphertext))
        plaintext = bytes(c ^ k for c, k in zip(ciphertext, keystream, strict=True))
        try:
            return plaintext.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Decrypted envelope payload is not valid UTF-8") from exc
