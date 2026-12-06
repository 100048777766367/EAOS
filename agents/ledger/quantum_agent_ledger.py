"""Cryptographic SHA3-256 Agent Ledger implementation."""

from __future__ import annotations

import hashlib
import json
from typing import Any


class QuantumAgentLedger:
    """Deterministic SHA3-256 cryptographic proof generator for agent actions."""

    def __init__(self) -> None:
        self._proof_history: list[str] = []

    @staticmethod
    def _serialize_inputs(args: tuple[Any, ...], kwargs: dict[str, Any]) -> bytes:
        canonical = json.dumps(
            {"args": [str(a) for a in args], "kwargs": {k: str(v) for k, v in sorted(kwargs.items())}},
            sort_keys=True,
            ensure_ascii=False,
        )
        return canonical.encode("utf-8")

    @classmethod
    def generate_agent_proof(cls, *args: Any, **kwargs: Any) -> str:
        """Compute deterministic SHA3-256 proof digest for the agent payload."""
        digest = hashlib.sha3_256(cls._serialize_inputs(args, kwargs)).hexdigest()
        return f"sha3_256:{digest}"

    @classmethod
    def verify_agent_proof(cls, proof: str, *args: Any, **kwargs: Any) -> bool:
        """Verify that a proof matches the SHA3-256 digest of the inputs."""
        expected = cls.generate_agent_proof(*args, **kwargs)
        return proof == expected

    def record_proof(self, *args: Any, **kwargs: Any) -> str:
        """Generate and retain a proof in ledger memory."""
        proof = self.generate_agent_proof(*args, **kwargs)
        self._proof_history.append(proof)
        return proof

    @property
    def history(self) -> tuple[str, ...]:
        """Return immutable snapshot of recorded proofs."""
        return tuple(self._proof_history)
