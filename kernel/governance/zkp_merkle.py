"""Real SHA-256 Merkle Tree Ledger Integrity & Tamper Verifier."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict

EMPTY_SHA256 = hashlib.sha256(b"").hexdigest()


class MerkleBlockProof(BaseModel):
    """Cryptographic Merkle proof computed over an append-only ledger."""

    model_config = ConfigDict(frozen=True)

    block_id: str = "block_0000"
    merkle_root: str = EMPTY_SHA256
    tx_count: int = 0
    tamper_detected: bool = False


def _compute_merkle_root(leaf_hashes: list[str]) -> str:
    """Compute pairwise SHA-256 Merkle root from leaf hex digests."""
    if not leaf_hashes:
        return EMPTY_SHA256
    level = list(leaf_hashes)
    while len(level) > 1:
        next_level: list[str] = []
        for idx in range(0, len(level), 2):
            left = level[idx]
            right = level[idx + 1] if idx + 1 < len(level) else left
            combined = hashlib.sha256(f"{left}:{right}".encode()).hexdigest()
            next_level.append(combined)
        level = next_level
    return level[0]


class MerkleLedgerVerifier:
    """Verifies JSONL ledger integrity, hash chains, and computes Merkle roots."""

    def verify_ledger_integrity(self, ledger_path: str) -> MerkleBlockProof:
        path = Path(ledger_path)
        if not path.exists() or not path.is_file():
            return MerkleBlockProof(
                block_id="block_0000",
                merkle_root=EMPTY_SHA256,
                tx_count=0,
                tamper_detected=False,
            )

        leaf_hashes: list[str] = []
        tamper_detected = False
        prev_event_hash: str | None = None

        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            leaf_hashes.append(hashlib.sha256(line.encode("utf-8")).hexdigest())
            try:
                record = json.loads(line)
            except ValueError:
                tamper_detected = True
                continue
            if not isinstance(record, dict):
                tamper_detected = True
                continue

            recorded_prev = record.get("previous_event_hash")
            recorded_hash = record.get("event_hash")
            if (
                prev_event_hash is not None
                and isinstance(recorded_prev, str)
                and recorded_prev != prev_event_hash
            ):
                tamper_detected = True
            if isinstance(recorded_hash, str) and recorded_hash:
                prev_event_hash = recorded_hash

        tx_count = len(leaf_hashes)
        return MerkleBlockProof(
            block_id=f"block_{tx_count:04d}",
            merkle_root=_compute_merkle_root(leaf_hashes),
            tx_count=tx_count,
            tamper_detected=tamper_detected,
        )
