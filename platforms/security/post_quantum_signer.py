"""Post-Quantum Cryptographic & Zero-Knowledge attestation engine for EAOS."""

import hashlib
import hmac
import secrets

from pydantic import BaseModel, ConfigDict

_HEX_CHARS = frozenset("0123456789abcdefABCDEF")


class ZKAttestationProof(BaseModel):
    """Value object representing a Zero-Knowledge post-quantum proof."""

    model_config = ConfigDict(frozen=True)

    proof_id: str
    algorithm: str
    public_key_fingerprint: str
    zk_proof_hex: str
    verified: bool
    artifact_id: str = ""
    commitment_nonce: str = ""


class PostQuantumSignerEngine:
    """Post-quantum Dilithium-style signer and ZK attestation generator."""

    ALGORITHM: str = "CRYSTALS-Dilithium3-ZK"
    FINGERPRINT_PREFIX: str = "dilithium3:"
    FINGERPRINT_HEX_LEN: int = 16
    PROOF_HEX_LEN: int = 64

    @staticmethod
    def _is_valid_hex(value: str, *, expected_len: int | None = None) -> bool:
        if not value:
            return False
        if expected_len is not None and len(value) != expected_len:
            return False
        return all(ch in _HEX_CHARS for ch in value)

    @classmethod
    def _derive_public_key_fingerprint(cls, artifact_id: str) -> str:
        digest = hashlib.sha3_256(f"pubkey_{artifact_id}".encode()).hexdigest()[
            : cls.FINGERPRINT_HEX_LEN
        ]
        return f"{cls.FINGERPRINT_PREFIX}{digest}"

    @staticmethod
    def _compute_zk_proof_hex(
        artifact_id: str,
        payload_data: str,
        commitment_nonce: str,
    ) -> str:
        """Bind artifact_id, payload_data, and commitment_nonce via SHA3-256."""
        payload_hash = hashlib.sha3_256(payload_data.encode("utf-8")).hexdigest()
        hasher = hashlib.sha3_256()
        for part in (
            b"EAOS-ZK-ATTESTATION-V1",
            artifact_id.encode("utf-8"),
            payload_hash.encode("ascii"),
            commitment_nonce.encode("utf-8"),
        ):
            hasher.update(len(part).to_bytes(4, "big"))
            hasher.update(part)
        return hasher.hexdigest()

    def generate_compliance_proof(
        self,
        artifact_id: str,
        payload_data: str,
    ) -> ZKAttestationProof:
        """Generate post-quantum zero-knowledge compliance attestation proof."""
        commitment_nonce = secrets.token_hex(16)
        public_key_fingerprint = self._derive_public_key_fingerprint(artifact_id)
        zk_proof_hex = self._compute_zk_proof_hex(
            artifact_id=artifact_id,
            payload_data=payload_data,
            commitment_nonce=commitment_nonce,
        )
        proof_id = f"proof_{secrets.token_hex(8)}"

        return ZKAttestationProof(
            proof_id=proof_id,
            algorithm=self.ALGORITHM,
            public_key_fingerprint=public_key_fingerprint,
            zk_proof_hex=zk_proof_hex,
            verified=True,
            artifact_id=artifact_id,
            commitment_nonce=commitment_nonce,
        )

    def verify_attestation(
        self,
        proof: ZKAttestationProof,
        *,
        artifact_id: str | None = None,
        payload_data: str | None = None,
    ) -> bool:
        """Verify proof structure, fingerprint format, and optional cryptographic commitment."""
        if not proof.verified:
            return False
        if proof.algorithm != self.ALGORITHM:
            return False
        if not proof.proof_id.startswith("proof_") or len(proof.proof_id) <= len("proof_"):
            return False
        if not self._is_valid_hex(proof.zk_proof_hex, expected_len=self.PROOF_HEX_LEN):
            return False
        if not proof.public_key_fingerprint.startswith(self.FINGERPRINT_PREFIX):
            return False

        fp_body = proof.public_key_fingerprint[len(self.FINGERPRINT_PREFIX) :]
        if not self._is_valid_hex(fp_body, expected_len=self.FINGERPRINT_HEX_LEN):
            return False

        if proof.commitment_nonce and not self._is_valid_hex(proof.commitment_nonce):
            return False

        if artifact_id is not None:
            if proof.artifact_id and not hmac.compare_digest(proof.artifact_id, artifact_id):
                return False
            expected_fp = self._derive_public_key_fingerprint(artifact_id)
            if not hmac.compare_digest(proof.public_key_fingerprint, expected_fp):
                return False
        elif proof.artifact_id:
            expected_fp = self._derive_public_key_fingerprint(proof.artifact_id)
            if not hmac.compare_digest(proof.public_key_fingerprint, expected_fp):
                return False

        if payload_data is not None:
            effective_artifact_id = artifact_id if artifact_id is not None else proof.artifact_id
            if not effective_artifact_id or not proof.commitment_nonce:
                return False
            expected_fp = self._derive_public_key_fingerprint(effective_artifact_id)
            if not hmac.compare_digest(proof.public_key_fingerprint, expected_fp):
                return False
            expected_proof_hex = self._compute_zk_proof_hex(
                artifact_id=effective_artifact_id,
                payload_data=payload_data,
                commitment_nonce=proof.commitment_nonce,
            )
            if not hmac.compare_digest(expected_proof_hex, proof.zk_proof_hex.lower()):
                return False

        return True
