"""Backward-compatible ObsidianVaultPort alias pointing to KnowledgeVaultPort."""

from __future__ import annotations

from packages.knowledge.ports.vault import KnowledgeVaultPort

ObsidianVaultPort = KnowledgeVaultPort

__all__ = ["KnowledgeVaultPort", "ObsidianVaultPort"]
