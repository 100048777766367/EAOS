"""Portable Repository-Docs Knowledge Vault Adapter (Enterprise/GitHub Default)."""

from __future__ import annotations

import os
import re
from pathlib import Path

from packages.knowledge.domain.vault import (
    EvidenceExportRequest,
    KnowledgeADR,
    KnowledgeVaultStatus,
)


def _default_repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


class RepoDocsVaultAdapter:
    """Zero-dependency Knowledge Vault adapter backed by in-repo Markdown & runtime evidence."""

    def __init__(
        self,
        repo_root: Path | None = None,
        evidence_dir: Path | None = None,
    ) -> None:
        self._repo_root = (repo_root or _default_repo_root()).resolve()
        self._docs_dir = self._repo_root / "docs"
        self._evidence_dir = (
            evidence_dir.resolve()
            if evidence_dir is not None
            else self._repo_root / "runtime" / "evidence" / "vault"
        )
        self._mode = os.getenv("EAOS_KNOWLEDGE_MODE", "ENTERPRISE")

    @property
    def vault_path(self) -> Path:
        """Return the active repository docs root path."""
        return self._docs_dir

    @property
    def is_available(self) -> bool:
        """Return whether the repository docs directory exists."""
        return self._docs_dir.exists() and self._docs_dir.is_dir()

    def get_status(self) -> KnowledgeVaultStatus:
        """Return summary status of the in-repo documentation knowledge store."""
        if not self.is_available:
            return KnowledgeVaultStatus(
                available=False,
                vault_path=self._docs_dir,
                mode=self._mode,
                total_notes=0,
                total_adrs=0,
                provider="repo-docs",
            )

        notes = list(self._docs_dir.rglob("*.md"))
        adr_dir = self._docs_dir / "adr"
        adrs = list(adr_dir.glob("ADR-*.md")) if adr_dir.is_dir() else []

        return KnowledgeVaultStatus(
            available=True,
            vault_path=self._docs_dir,
            mode=self._mode,
            total_notes=len(notes),
            total_adrs=len(adrs),
            provider="repo-docs",
        )

    def get_constitution_rules(self) -> str:
        """Read the repository's supreme Architecture Constitution."""
        candidates = [
            self._repo_root / "ARCHITECTURE_CONSTITUTION.md",
            self._docs_dir / "ARCHITECTURE_CONSTITUTION.md",
        ]
        for path in candidates:
            if path.is_file():
                try:
                    return path.read_text(encoding="utf-8")
                except OSError:
                    return ""
        return ""

    def get_active_adrs(self) -> list[KnowledgeADR]:
        """Read all ADR records from docs/adr/."""
        adr_dir = self._docs_dir / "adr"
        if not adr_dir.is_dir():
            return []

        results: list[KnowledgeADR] = []
        for file_path in sorted(adr_dir.glob("ADR-*.md")):
            try:
                content = file_path.read_text(encoding="utf-8")
            except OSError:
                continue

            status = self._extract_status(content)
            title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
            title = title_match.group(1).strip() if title_match else file_path.stem

            results.append(
                KnowledgeADR(
                    adr_id=file_path.stem,
                    title=title,
                    status=status,
                    path=file_path,
                    content=content,
                )
            )
        return results

    def export_evidence_note(
        self, request: EvidenceExportRequest
    ) -> Path | None:
        """Write verified evidence artifact into runtime/evidence/vault/."""
        if not self.is_available:
            return None

        try:
            self._evidence_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            return None

        slug = re.sub(r"[^\w\-]", "_", request.title).strip("_").upper() or "NOTE"
        target_path = self._evidence_dir / f"EVID_{slug}.md"

        body = (
            "---\n"
            "type: evidence\n"
            "status: verified\n"
            f'hash: "{request.evidence_hash}"\n'
            f'task_id: "{request.task_id}"\n'
            "provider: repo-docs\n"
            "---\n\n"
            f"# Evidence — {request.title}\n\n"
            "## Claim\n"
            f"{request.claim}\n\n"
            "## Method & Result\n"
            f"{request.result}\n\n"
            "## Integrity Proof\n"
            f"- **SHA-256 Hash**: `{request.evidence_hash}`\n"
            "- **Source**: `EAOS Autonomous Engine`\n"
        )

        try:
            target_path.write_text(body, encoding="utf-8")
            return target_path
        except OSError:
            return None

    @staticmethod
    def _extract_status(content: str) -> str:
        match = re.search(
            r"^status:\s*([^\r\n]+)$", content, re.MULTILINE | re.IGNORECASE
        )
        if match:
            return match.group(1).strip().strip("\"'")
        return "accepted"
