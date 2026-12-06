# ADR-006: Executable Governance Protocol (OPA/Rego, WAL & SHA-256 Evidence)

## Metadata
- **ID:** ADR-006
- **Status:** Accepted
- **Scope:** `apps/api/middleware/`, `packages/evolution/`, `eaos_swe_agent.py`, `docs/operations/EVIDENCE_LEDGER.md`
- **Governed By:** `ARCHITECTURE_CONSTITUTION.md` (P6, P8, P9, R1 `INTELLIGENCE != AUTHORITY`)

## Context
Static governance guidelines cannot prevent unauthorized mutations, silent test bypasses, or unverified AI patches during autonomous execution. EAOS must enforce policy and cryptographic auditability programmatically at runtime.

## Decision
Establish the **Executable Governance Protocol** across all execution paths:
1. **Policy-as-Code Gate:** Every mutation request passes through `PolicyEnforcementMiddleware` and `GovernancePolicyEnforcer` backed by `NativeRegoCompiler` (OPA/Rego rules). Protected artifacts (`ARCHITECTURE_CONSTITUTION.md`, `.git/`, `.env`) and unapproved critical mutations fail closed (`DENIED`).
2. **Append-Only WAL & SHA-256 Sealing:** `TaskLifecycleService` and `EAOS_SWE_Agent` record lifecycle transitions (`ACCEPTED -> PLANNING -> AUTHORIZATION -> EXECUTING -> VERIFYING -> COMPLETED/FAILED/DENIED`) and seal completion/denial artifacts via `seal_evidence()` (SHA-256 + Merkle ledger).
3. **Memory Safety Precedent (PR-1002):** `SplayCacheKnowledgeRepository` enforces bounded eviction (`max_capacity=1000`, `IdempotencyService`) ratified by Council Vote (`TX-EVO-MEM-1002`).

## Consequences
- Guarantees deterministic authorization and verifiable evidence before any task is marked complete.
- Requires all Rego input payloads to match `NativeRegoCompiler` typed evaluation contracts.

## Verification
- Verified by `tests/contract/test_swe_agent_contracts.py` (`5/5 PASS`, Scenarios A–D) and `tests/security/test_soc_security.py`.
