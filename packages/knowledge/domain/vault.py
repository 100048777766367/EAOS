"""Neutral Domain Models for EAOS Knowledge Vault."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

__all__ = [
    "EvidenceExportRequest",
    "KnowledgeADR",
    "KnowledgeVaultStatus",
    "VaultADR",
    "VaultStatus",
]


@dataclass(frozen=True, slots=True)
class KnowledgeVaultStatus:
    """Status of the active Knowledge Vault backend."""

    available: bool
    vault_path: Path
    mode: str
    total_notes: int = 0
    total_adrs: int = 0
    provider: str = "repo-docs"
    checked_at: datetime = field(
        default_factory=lambda: datetime.now(UTC)
    )


@dataclass(frozen=True, slots=True)
class KnowledgeADR:
    """Architectural Decision Record loaded from the active Knowledge Vault."""

    adr_id: str
    title: str
    status: str
    path: Path
    content: str


@dataclass(frozen=True, slots=True)
class EvidenceExportRequest:
    """Request payload to export a verified evidence note to the vault."""

    title: str
    claim: str
    result: str
    evidence_hash: str
    task_id: str = ""


VaultStatus = KnowledgeVaultStatus
VaultADR = KnowledgeADR
