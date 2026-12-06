# ADR-0013: Live Digital Twin, Governed Multi-Agent Execution & Autonomous Loop Convergence

## Metadata
- **ID:** ADR-0013
- **Status:** Accepted (Ratified by EAOS Constitutional Amendment Council — 5/5 BFT Synod)
- **Council Audit TX:** `TX-AMEND-6D962E7F` · **Evolution TX:** `TX-EVO-AC642157`
- **Scope:** `digitaltwin/`, `apps/api/app/routers/digital_twin.py`, `apps/api/app/routers/agents.py`, `agents/orchestrator.py`, `packages/reflection/`, `packages/learning/`, `packages/autonomous/`, `apps/api/app/routers/tasks.py`, `apps/api/app/capability_contracts.py`, `kernel/runtime/main.py`
- **Related:** `ADR-0009`, `ADR-0010`, `ADR-0011`, `ADR-0012`, `ROADMAP.md` (Engineering Platform, AI Governance, Computational Governance)

## Context
System audit following Sprint 2 identified five high-impact live disconnects:
1. `EnterpriseDigitalTwinOrchestrator` (`digitaltwin/twin_orchestrator.py`) returned static hardcoded components instead of projecting live telemetry from `.eaos/runtime/*.json` and `.eaos/fixes/`, and had no Gateway router.
2. `apps/api/app/routers/agents.py` (`/v1/agents/execute`) returned hardcoded mock strings without OPA policy evaluation, `agent_registry` lifecycle tracking, on-demand Fix Memory consultation, or real worker execution; `agents/orchestrator.py` returned a static 5-item list literal without running real workers.
3. `packages/reflection/`, `packages/learning/`, and `packages/autonomous/` contained corrupted UTF-8 mojibake and ignored injected services: `AnalyzeReflectionUseCase` hardcoded `BoundaryViolation` for every failure, `IngestLearningUseCase` ignored non-boundary causes, and `RunAutonomousLoopUseCase` emitted random UUID stubs without invoking any injected repositories or `EvolutionGovernanceCouncil`.
4. `apps/api/app/routers/tasks.py` (`task_events` WebSocket) deadlocked indefinitely after a task reached a terminal state because `asyncio.gather(sender(), receiver())` waited forever on `receiver()`.
5. `apps/api/app/capability_contracts.py` still listed `self_healing.loop` as `contract_gap` while omitting `agents.execution` and `digital_twin.enterprise`, and `kernel/runtime/main.py` only printed placeholder text without verifying constitutional files.

## Decision
1. **Live Enterprise Digital Twin:** Connect `EnterpriseDigitalTwinOrchestrator` to `.eaos/runtime/*.json` and `FixKnowledgeService`; upgrade `EnterpriseTwinSimulationEngine` to evaluate historical failed repair strategies; expose `/v1/digital-twin/{state,simulate,components/{component}/history,graph}` via `apps/api/app/routers/digital_twin.py` mounted in `master_routes.py`.
2. **Governed Multi-Agent Execution & Real Swarm:** Replace mock `/v1/agents/execute` with fail-closed OPA Rego policy guard, `ExecuteAgentLifecycleUseCase` state transitions in `agent_registry`, strictly on-demand `FixKnowledgeService` consultation (zero I/O on routine prompts), real worker dispatch (`PlannerWorker`, `ArchitectWorker`, `SecurityWorker`), SHA3-256 `QuantumAgentLedger` proofs, `/v1/agents`, `/v1/agents/performance`, and `/v1/agents/swarm/execute` backed by real `AutonomousAgentSwarm`.
3. **Closed-Loop Autonomous Reflection & Learning:** Repair UTF-8 encoding across `packages/reflection`, `packages/learning`, `packages/autonomous`; implement dynamic multi-category root-cause diagnosis & learning extraction; wire all 9 stages of `RunAutonomousLoopUseCase` (`Observe → Reflect → Learn → Predict → Simulate → Rewrite → Council → Approve → Deploy`) to real injected repositories and `EvolutionGovernanceCouncil`.
4. **Task WebSocket Deadlock Fix & Contract Convergence:** Fix `/api/v1/tasks/{task_id}/events` shutdown using `asyncio.wait(..., return_when=asyncio.FIRST_COMPLETED)` + graceful close (`code=1000`); promote `self_healing.loop` and register `agents.execution` and `digital_twin.enterprise` in `capability_contracts.py`; upgrade `kernel/runtime/main.py` with stdlib-only constitutional integrity self-check (`kernel -> []`).

## Verification
- Verified by `tests/test_sprint3_live_convergence.py`, `tests/test_capability_contracts.py`, `tests/e2e/test_end_to_end_autonomous_cycle.py`, `tests/unit/agent/test_autonomous_agents_package.py`, `tests/unit/digitaltwin/test_digital_twin_package.py`, full Sprint 1 & 2 regression suites, `ruff check`, `mypy --follow-imports=silent`, and `.eaos/runtime/` re-materialization (`verify_registries().all_valid == True`).
