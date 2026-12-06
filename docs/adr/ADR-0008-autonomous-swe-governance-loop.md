# ADR-0008: Autonomous SWE Execution & Self-Learning Postmortem Loop

## Metadata
- **ID:** ADR-0008
- **Status:** Accepted
- **Scope:** `eaos_swe_agent.py`, `docs/operations/ERROR_HISTORY.md`, `tests/contract/test_swe_agent_contracts.py`
- **Related:** `ARCHITECTURE_CONSTITUTION.md` (P8, P9, Level 4 Adaptive), `TASK.md` (T-009)

## Context
Autonomous coding loops fail silently or repeat known mistakes unless state transitions, policy gates, verification checks, and postmortem incident knowledge are formally bound together.

## Decision
1. `EAOS_SWE_Agent` executes an explicit state machine (`ACCEPTED -> PLANNING -> AUTHORIZATION -> EXECUTING -> VERIFYING -> COMPLETED/FAILED/DENIED`, with `DIAGNOSING -> REPAIRING` self-healing) guarded by `GovernancePolicyEnforcer`, `verify_dxs_architecture()`, `run_pytest_validation()`, and SHA-256 `seal_evidence()`.
2. Failures are treated as **first-class learning resources**: root causes and generalized remedies are recorded in `docs/operations/ERROR_HISTORY.md` (and synced to Obsidian `09_PROBLEMS/EAOS_PROBLEM_REGISTER.md`) to prevent regression across `tests/`, `pyproject.toml`, and `packages/`.

## Verification
- Verified by `tests/contract/test_swe_agent_contracts.py` (`5/5 PASS` covering Scenarios A–D) and `mypy --strict eaos_swe_agent.py` (0 errors).
