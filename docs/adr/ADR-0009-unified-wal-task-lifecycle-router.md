# ADR-0009: Unified WAL-Backed Gateway Task Lifecycle Router

## Metadata
- **ID:** ADR-0009
- **Status:** Accepted (Ratified by EAOS Constitutional Amendment Council — 5/5 BFT Synod)
- **Council Audit TX:** `TX-AMEND-4478E4D2` · **Evolution TX:** `TX-EVO-D5C9B7AC`
- **Scope:** `apps/api/app/routers/master_routes.py`, `apps/api/app/routers/tasks.py`, `apps/api/app/routers/task_lifecycle.py`
- **Related:** `ADR-0001`, `ADR-006`, `ADR-0008`, `ARCHITECTURE_CONSTITUTION.md` (P4, Level 3–4)

## Context
`apps/api/app/routers/master_routes.py` previously mounted `apps/api/app/routers/task_lifecycle.py` (a simulated router using `asyncio.sleep` and hardcoded mock diffs/tests), leaving `apps/api/app/routers/tasks.py` (backed by the real WAL, OPA, DXS, and Fix Memory `TaskLifecycleService`) unmounted.

## Decision
1. Mount `apps.api.app.routers.tasks:router` as the sole authoritative Task Lifecycle router in `apps/api/app/routers/master_routes.py`.
2. Extend `apps/api/app/routers/tasks.py` with backward-compatible endpoints (`/api/v1/tasks/{task_id}/diffs`, `/verification`, `/authorize`, `/reject`, and `/api/v1/control/{pause,resume,intervene,abort}/{task_id}`) backed by `task_lifecycle_service`, `task_control_plane`, and `self_healing_engine` so AIDE UI (`RealEaosAdapter`) works seamlessly without fake stubs.
3. Mark `apps/api/app/routers/task_lifecycle.py` as deprecated compatibility code (non-destructive).

## Consequences
- Every Gateway task executes under real OPA/Rego governance, SHA-256 WAL persistence, crash recovery, and `.eaos/` Fix Memory.
- Zero breaking changes for AIDE frontend endpoints or existing contract tests.

## Verification
- Verified by `tests/test_e2e_council_aide_gateway_vault.py`, `tests/test_autonomous_swe_lifecycle.py`, and `tests/contract/test_swe_agent_contracts.py`.
