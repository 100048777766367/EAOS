"""Factory selecting the active Knowledge Vault backend (Repo Docs vs Optional Obsidian)."""

from __future__ import annotations

import os
from pathlib import Path

from packages.knowledge.infrastructure.obsidian_adapter import ObsidianVaultAdapter
from packages.knowledge.infrastructure.repo_docs_vault_adapter import (
    RepoDocsVaultAdapter,
)
from packages.knowledge.ports.vault import KnowledgeVaultPort

__all__ = ["create_knowledge_vault_adapter"]


def create_knowledge_vault_adapter(
    provider: str | None = None,
    *,
    vault_path: Path | None = None,
    repo_root: Path | None = None,
) -> KnowledgeVaultPort:
    """Resolve the active Knowledge Vault adapter.

    - ``docs``: Always use the portable in-repo ``docs/`` adapter (Enterprise/GitHub default).
    - ``obsidian``: Use the local Obsidian external vault adapter.
    - ``auto`` (default): Use Obsidian when explicitly configured via ``EAOS_KNOWLEDGE_VAULT_PATH``
      (or ``vault_path``) and present on disk; otherwise use ``RepoDocsVaultAdapter``.
    """
    selected = (provider or os.getenv("EAOS_VAULT_PROVIDER") or "auto").strip().lower()

    if selected == "docs":
        return RepoDocsVaultAdapter(repo_root=repo_root)

    if selected == "obsidian":
        return ObsidianVaultAdapter(vault_path=vault_path)

    obsidian_candidate = ObsidianVaultAdapter(vault_path=vault_path)
    if obsidian_candidate.is_available:
        return obsidian_candidate

    return RepoDocsVaultAdapter(repo_root=repo_root)
