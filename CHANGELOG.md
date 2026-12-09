# Changelog

All notable changes to **EAOS (Enterprise Architecture Operating System)** are documented in this file following [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and Semantic Versioning.

## [3.0.0] - 2026-12-07 (Centennial Enterprise Baseline)

### Added
- **Constitutional Amendment Council (`kernel/governance/constitution_amendment.py`):** 5-Board Federated Council (`Governance`, `Security`, `Architecture`, `Quality`, `Knowledge`) with OPA/Rego policy guard, hard Security/Governance VETO enforcement, DXS AST checks, and BFT Synod quorum (`>= 4` nodes, `>= 3` approvals).
- **Closed-Loop Autonomous SWE Engine (`eaos_swe_agent.py`, `apps/api/app/task_lifecycle/`):** 3-cycle Tri-Loop verification & self-repair, atomic pre-mutation snapshot rollback, crash-safe WAL recovery, and `ErrorHistoryStore` postmortem self-learning (`docs/operations/ERROR_HISTORY.md`).
- **Dual-Mode Knowledge Vault (`packages/knowledge/`):** Portable in-repo documentation default (`EAOS_VAULT_PROVIDER=docs`) for public GitHub and enterprise Docker/Linux deployments, plus optional local Obsidian hot-plug via `.env`.
- **Live Observability & Production Probes (`platforms/telemetry/observability.py`, `apps/api/app/routers/`):** Real `/health`, `/ready` (200/503), and Prometheus `/metrics` exposition, per-request UUID trace headers, and Prometheus + Loki + Grafana provisioning.
- **Enterprise Governance Documentation:** `docs/SYSTEM_DEFINITION.md`, `docs/STAKEHOLDER_AND_CUSTOMER_MODEL.md`, `CONTRIBUTING.md`, hardened `SECURITY.md`, `.github/CODEOWNERS`, structured GitHub Issue Forms, `PRODUCTION_GITHUB_RELEASE_CHECKLIST.md`, and `reports/ARB_AUDIT_REPORT_2026-11-27.md`.
- **Pre-Release Readiness Gate (`scripts/verify_release_readiness.py`):** Automated verification for GitHub hygiene (0 secrets/dumps/backups), Docker Compose schema, public vault mode, live API probes, and container hardening.

### Changed
- **Hardened Production Stack (`infra/docker/Dockerfile.prod`, `infra/compose/docker-compose.prod.yml`, `.dockerignore`):** Non-root `eaos` container user, `/health` `HEALTHCHECK`, 10 production services with `no-new-privileges:true`, `cap_drop: ALL`, and loopback port bindings.
- **Zero-Fake Core Runtime:** Replaced placeholder stubs in `tools/cli/main.py`, `kernel/governance/zkp_merkle.py`, `packages/governance/domain/policy_evaluator.py`, `packages/governance/adapters/federated_boards_adapter.py`, `agents/ledger/quantum_agent_ledger.py`, `services/service_orchestrator.py`, `tools/chaos/swarm_rag_chaos_adapter.py`, and API routers (`governance`, `autonomous`, `control`, `dxs_router`, `federation`, `security`).
- **CI/CD Pipelines (`.github/workflows/`):** Upgraded `ci.yml`, `docker.yml`, `release-publish.yml`, and `security-sast.yml` to `uv` + Python 3.14 with strict Ruff, MyPy, DXS validation, Bandit/Trivy SAST, and 63 verified tests.
- **Licensing:** Adopted the **Apache License 2.0** (`LICENSE`, `pyproject.toml`, `README.md`) for the public enterprise baseline.

### Removed
- Removed `.github/README.md` (which previously shadowed root `README.md` on GitHub), broken web template workflows (`manuall.yml`, `defender-for-devops.yml`, `mayhem-for-api.yml`), and unreferenced duplicate directories (`platform/`, `governances/`, `docs/adrs/`, `docs/decisions/`, `docs/__init__.py`).
