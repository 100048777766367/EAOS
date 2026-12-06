"""Knowledge Vault Port Contract for EAOS."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol


class KnowledgeVaultPort(Protocol):
    """Port for external knowledge vault integrations."""

    @property
    def is_mounted(self) -> bool:
        """Return True if the external vault is connected and readable."""
        ...

    def get_constitution(self) -> str:
        """Retrieve the constitutional text from the knowledge vault."""
        ...

    def list_adrs(self) -> list[dict[str, Any]]:
        """List active Architecture Decision Records."""
        ...

    def export_evidence(
        self,
        title: str,
        claim: str,
        result: str,
        evidence_hash: str,
        task_id: str | None = None,
    ) -> Path | None:
        """Export cryptographic evidence record into vault."""
        ...
