# ADR-0005: Pluggable Knowledge Vault Port (Public RepoDocs vs Optional Obsidian)

## Metadata
- **ID:** ADR-0005
- **Status:** Accepted
- **Scope:** `packages/knowledge/`, `apps/api/app/routers/knowledge_vault.py`, `apps/aide/src/components/shell/KnowledgeVaultIndicator.tsx`
- **Related:** `ARCHITECTURE_CONSTITUTION.md` (P5, R14)

## Context
An external local Obsidian vault is useful for personal architectural synthesis on a developer workstation, but public GitHub users and enterprise Docker/Linux deployments cannot depend on machine-specific paths or Obsidian installations.

## Decision
Abstract Knowledge Vault access behind a neutral Hexagonal port:
1. `packages/knowledge/domain/vault.py` & `packages/knowledge/ports/vault.py` define `KnowledgeVaultPort` and neutral DTOs (`KnowledgeVaultStatus`, `KnowledgeADR`, `EvidenceExportRequest`).
2. `RepoDocsVaultAdapter` (`repo_docs_vault_adapter.py`) is the portable **Public / Enterprise default**, reading `ARCHITECTURE_CONSTITUTION.md` & `docs/adr/ADR-*.md` and writing evidence to `runtime/evidence/vault/`.
3. `ObsidianVaultAdapter` (`obsidian_adapter.py`) is an **optional hot-plug adapter** configured solely via environment variables (`EAOS_VAULT_PROVIDER`, `EAOS_KNOWLEDGE_VAULT_PATH`) in gitignored `.env`.
4. `create_knowledge_vault_adapter()` (`vault_factory.py`) resolves `docs`, `obsidian`, or `auto` cleanly.

## Verification
- Verified by `tests/test_obsidian_vault.py` (`5/5 PASS`), `mypy --strict` (0 errors across 8 files), `ruff check`, and `apps/aide` `tsc --noEmit`.
