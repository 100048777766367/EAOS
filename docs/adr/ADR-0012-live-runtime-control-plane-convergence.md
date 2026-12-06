# ADR-0012: Live Runtime Control Plane Materialization & Control Room Convergence

## Metadata
- **ID:** ADR-0012
- **Status:** Accepted (Ratified by EAOS Constitutional Amendment Council — 5/5 BFT Synod)
- **Council Audit TX:** `TX-AMEND-8E8177BB` · **Evolution TX:** `TX-EVO-7776D2A5`
- **Scope:** `runtime/control_plane.py`, `runtime/runtime_manager.py`, `apps/api/app/lifespan.py`, `apps/api/app/routers/runtime_control.py`, `apps/api/app/routers/dashboard.py`, `apps/api/app/routers/master_routes.py`, `.eaos/runtime/`
- **Related:** `ADR-0009`, `ADR-0010`, `ADR-0011`, `ROADMAP.md` (Runtime Platform)

## Context
System audit revealed three runtime gaps:
1. All five `.eaos/runtime/*.json` control-plane registries (`runtime-state.json`, `service-registry.json`, `endpoint-registry.json`, `process-registry.json`, `health-snapshot.json`) were empty 0-byte placeholders.
2. `runtime/runtime_manager.py` and `runtime/registry/service_registry_engine.py` contained broken bare local imports that failed under monorepo execution.
3. `apps/api/app/routers/master_routes.py` omitted `dashboard_router`, causing `/dashboard/constitutional-fitness` and `/dashboard/federation/raft-cluster` to return HTTP 404, while `/dashboard/constitutional-fitness` returned hardcoded scores instead of live verification evidence.

## Decision
1. Implement `RuntimeControlPlaneService` in `runtime/control_plane.py` to introspect real FastAPI routes, live processes, registered platform services, DXS AST compliance, 11-Board Governance compliance, Knowledge Vault status, and `.eaos/` Fix Memory / WAL counts, atomically writing SHA-256 signed JSON snapshots into all five `.eaos/runtime/*.json` files with deterministic `verify_registries()` and `reconcile_and_recover()`.
2. Wire `RuntimeControlPlaneService` into `apps/api/app/lifespan.py` (startup `RUNNING` + graceful shutdown `STOPPED`) and expose `/v1/runtime/*` via `apps/api/app/routers/runtime_control.py`.
3. Repair `runtime/runtime_manager.py` and `runtime/registry/service_registry_engine.py` package-qualified imports and connect `RuntimeManager.control_plane`.
4. Restore `dashboard_router` in `master_routes.py` and replace hardcoded `/dashboard/constitutional-fitness` checks with live DXS + 11-Board + Constitution verification; register `runtime.control_plane` and `governance.council` in `capability_contracts.py`.

## Verification
- Verified by `tests/test_runtime_control_plane.py`, `tests/test_enterprise_capability_routers.py` (`8/8 PASS`), `ruff check`, and `mypy --strict`.
