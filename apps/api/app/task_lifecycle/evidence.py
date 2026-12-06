"""Evidence and cryptographic evidence sealer."""

from __future__ import annotations

import hashlib
from typing import Any


def seal_evidence(
    task_id: str,
    kind: str,
    output: str | None = "",
) -> dict[str, Any]:
    """Create a deterministic SHA-256 evidence seal."""
    raw_token = f"{task_id}:{kind}:{output or ''}"
    evidence_hash = hashlib.sha256(
        raw_token.encode("utf-8")
    ).hexdigest()

    return {
        "evidence_id": f"evidence_{task_id}_{kind}",
        "evidence_hash": evidence_hash,
        "kind": kind,
        "task_id": task_id,
    }


_seal_evidence = seal_evidence
