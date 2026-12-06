"""Neutral Port interface for EAOS Knowledge Vault backends."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from packages.knowledge.domain.vault import (
    EvidenceExportRequest,
    KnowledgeADR,
    KnowledgeVaultStatus,
)

__all__ = ["KnowledgeVaultPort"]


class KnowledgeVaultPort(Protocol):
    """Port specification for pluggable Knowledge Vault adapters (Repo Docs, Obsidian, etc.)."""

    @property
    def is_available(self) -> bool: ...

    def get_status(self) -> KnowledgeVaultStatus: ...

    def get_constitution_rules(self) -> str: ...

    def get_active_adrs(self) -> list[KnowledgeADR]: ...

    def export_evidence_note(
        self, request: EvidenceExportRequest
    ) -> Path | None: ...
