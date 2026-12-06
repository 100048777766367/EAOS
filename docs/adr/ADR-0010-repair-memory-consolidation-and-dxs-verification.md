# ADR-0010: Repair Memory Single Source of Truth & Real DXS Self-Healing Verification

## Metadata
- **ID:** ADR-0010
- **Status:** Accepted (Ratified by EAOS Constitutional Amendment Council — 5/5 BFT Synod)
- **Council Audit TX:** `TX-AMEND-78621EB4` · **Evolution TX:** `TX-EVO-1BC4DFCA`
- **Scope:** `packages/memory/`, `.eaos/`, `dxs/self_healing/engine.py`, `memory/`, `packages/architecture_memory/`, `ai/memory/`, `tools/ops/`
- **Related:** `ADR-0008`, `ARCHITECTURE_CONSTITUTION.md` (P4, P12)

## Context
System audit revealed 5 overlapping memory abstractions (`packages/memory`, `memory/`, `packages/architecture_memory/`, `packages/evolution/domain/enterprise_memory.py`, `ai/memory/`), disconnected repair logs, and `dxs/self_healing/engine.py` unconditionally reporting `status="HEALED"` without executing verification checks.

## Decision
1. Designate `packages/memory` (`FixKnowledgeService` + `FileFixKnowledgeStore` under `.eaos/{failures,fixes,lessons,events}/`) paired with `ErrorHistoryStore` (`docs/operations/ERROR_HISTORY.md`) as the single authoritative repair-knowledge store.
2. Mark legacy overlapping stubs (`memory/enterprise_memory.py`, `packages/architecture_memory/application/use_cases.py`, `ai/memory/memory_engine.py`, `tools/ops/multi_strategy_auto_heal.py`) as deprecated compatibility shims without deleting them so existing unit tests remain green.
3. Upgrade `dxs/self_healing/engine.py` to run real `ArchitectureChecker` verification (and honor real failure signals) before recording `HEALED` vs `FAILED` into the Merkle-hashed `EvidenceLedger` and `EvidenceTimeline`.

## Consequences
- Eliminates silent false-positive healing in `/v1/dxs/self-healing/execute`.
- Clarifies canonical ownership of failure/fix/lesson memory without breaking legacy test suites.

## Verification
- Verified by `tests/test_fix_memory_integration.py`, `tests/test_e2e_council_aide_gateway_vault.py`, and `tests/test_enterprise_capability_routers.py`.
