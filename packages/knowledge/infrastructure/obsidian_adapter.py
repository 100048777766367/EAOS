"""Obsidian Hot-Plug Vault Adapter implementation."""

from __future__ import annotations

import os
import re
from pathlib import Path

from packages.knowledge.domain.vault import (
    EvidenceExportRequest,
    KnowledgeADR,
    KnowledgeVaultStatus,
)


class ObsidianVaultAdapter:
    """Optional local hot-plug adapter for an external Obsidian Vault."""

    def __init__(self, vault_path: Path | None = None) -> None:
        raw_path = os.getenv("EAOS_KNOWLEDGE_VAULT_PATH", "").strip()
        if vault_path is not None:
            self._vault_path: Path | None = vault_path.resolve()
        elif raw_path:
            self._vault_path = Path(raw_path).resolve()
        else:
            self._vault_path = None
        self._mode = os.getenv("EAOS_KNOWLEDGE_MODE", "BUILD")

    @property
    def vault_path(self) -> Path:
        """Return the configured vault root path (or empty Path when unconfigured)."""
        return self._vault_path if self._vault_path is not None else Path()

    @property
    def is_available(self) -> bool:
        """Return whether vault path is configured, exists, and is a directory."""
        return (
            self._vault_path is not None
            and self._vault_path.exists()
            and self._vault_path.is_dir()
        )

    def get_status(self) -> KnowledgeVaultStatus:
        """Return summary status of the mounted vault."""
        if not self.is_available or self._vault_path is None:
            return KnowledgeVaultStatus(
                available=False,
                vault_path=self.vault_path,
                mode=self._mode,
                total_notes=0,
                total_adrs=0,
                provider="obsidian",
            )

        notes = list(self._vault_path.rglob("*.md"))
        adrs = list((self._vault_path / "08_DECISIONS").glob("*.md"))

        return KnowledgeVaultStatus(
            available=True,
            vault_path=self._vault_path,
            mode=self._mode,
            total_notes=len(notes),
            total_adrs=len(adrs),
            provider="obsidian",
        )

    def get_constitution_rules(self) -> str:
        """Read constitution rules from vault if present."""
        if not self.is_available or self._vault_path is None:
            return ""

        path = (
            self._vault_path
            / "03_CONSTITUTION"
            / "EAOS_CONSTITUTION.md"
        )
        if not path.is_file():
            return ""

        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            return ""

    def get_active_adrs(self) -> list[KnowledgeADR]:
        """Read all ADR records from 08_DECISIONS directory."""
        if not self.is_available or self._vault_path is None:
            return []

        adr_dir = self._vault_path / "08_DECISIONS"
        if not adr_dir.is_dir():
            return []

        results: list[KnowledgeADR] = []
        for file_path in sorted(adr_dir.glob("*.md")):
            try:
                content = file_path.read_text(encoding="utf-8")
            except OSError:
                continue

            status = self._extract_frontmatter_field(
                content, "status", default="unknown"
            )
            title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
            title = (
                title_match.group(1).strip()
                if title_match
                else file_path.stem
            )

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
        """Write evidence artifact into 11_EVIDENCE folder."""
        if not self.is_available or self._vault_path is None:
            return None

        evidence_dir = self._vault_path / "11_EVIDENCE"
        try:
            evidence_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            return None

        slug = re.sub(r"[^\w\-]", "_", request.title)
        slug = slug.strip("_").upper()
        target_path = evidence_dir / f"EVID_{slug}.md"

        body = (
            "---\n"
            "type: evidence\n"
            "status: verified\n"
            f'hash: "{request.evidence_hash}"\n'
            f'task_id: "{request.task_id}"\n'
            "tags:\n"
            "  - eaos/evidence\n"
            "---\n\n"
            f"# Evidence — {request.title}\n\n"
            "## Claim\n"
            f"{request.claim}\n\n"
            "## Method & Result\n"
            f"{request.result}\n\n"
            "## Integrity Proof\n"
            f"- **SHA-256 Hash**: `{request.evidence_hash}`\n"
            "- **Source**: `EAOS Autonomous Engine`\n\n"
            "## Related Links\n"
            "- [[03_CONSTITUTION/EAOS_CONSTITUTION|Constitution]]\n"
            "- [[04_PHASES/EAOS_PHASE_MAP|Phase Map]]\n"
        )

        try:
            target_path.write_text(body, encoding="utf-8")
            return target_path
        except OSError:
            return None

    @staticmethod
    def _extract_frontmatter_field(
        content: str, field_name: str, default: str = ""
    ) -> str:
        pattern = rf"^{field_name}:\s*([^\r\n]+)$"
        match = re.search(
            pattern, content, re.MULTILINE | re.IGNORECASE
        )
        if match:
            return match.group(1).strip().strip("\"'")
        return default
