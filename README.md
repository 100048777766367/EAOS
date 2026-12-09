# EAOS — Enterprise Architecture Operating System (v3.0)

[![CI Pipeline](https://github.com/100048777766367/EAOS/actions/workflows/ci.yml/badge.svg)](https://github.com/100048777766367/EAOS/actions/workflows/ci.yml)
[![Docker Build](https://github.com/100048777766367/EAOS/actions/workflows/docker.yml/badge.svg)](https://github.com/100048777766367/EAOS/actions/workflows/docker.yml)
[![Security SAST](https://github.com/100048777766367/EAOS/actions/workflows/security-sast.yml/badge.svg)](https://github.com/100048777766367/EAOS/actions/workflows/security-sast.yml)
[![CodeQL](https://github.com/100048777766367/EAOS/actions/workflows/codeql.yml/badge.svg)](https://github.com/100048777766367/EAOS/actions/workflows/codeql.yml)
![Python 3.14+](https://img.shields.io/badge/python-3.14%2B-blue.svg)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
![Constitution v3.0](https://img.shields.io/badge/constitution-v3.0%20Centennial-0f766e.svg)

> **Executable Enterprise Architecture · Governed Autonomous Engineering · Zero-Trust Constitutional Operations**

EAOS transforms Enterprise Architecture from static slide decks and drifting documentation into executable software governed by policy-as-code (OPA/Rego), BFT Synod consensus, cryptographic evidence ledgers, and live observability.

---

## System Architecture

```mermaid
flowchart LR
    Human["Human / Operator / CI"] --> Gateway["API Gateway (apps/api) & Thin UI (apps/aide)"]
    Gateway --> Policy["OPA / Rego Guard & 5-Board Constitutional Council (kernel/)"]
    Gateway --> SWE["Closed-Loop Autonomous SWE Engine (3-Cycle Repair + Atomic Rollback)"]
    Gateway --> DXS["DXS Validator & AST Boundary Checker (dxs/)"]
    SWE --> Vault["Dual-Mode Knowledge Vault (RepoDocs default / Optional Obsidian)"]
    SWE --> History["Postmortem Self-Learning (ERROR_HISTORY.md)"]
    Gateway --> Telemetry["Live Prometheus /metrics · Loki Logs · Grafana Dashboards"]
```

---

## Core Enterprise Capabilities

- **Constitutional Amendment Council (`kernel/governance/`):** 5-Board Federated Council (`Governance`, `Security`, `Architecture`, `Quality`, `Knowledge`) enforcing OPA/Rego gates, hard Security/Governance VETO rules, DXS AST compliance, and BFT Synod quorum (`>= 4` nodes / `>= 3` approvals).
- **Closed-Loop Autonomous SWE Engine (`eaos_swe_agent.py`, `apps/api/app/task_lifecycle/`):** Tri-loop verification and self-repair (up to 3 cycles) with pre-mutation atomic snapshot rollback, crash-safe WAL replay, and postmortem self-learning (`docs/operations/ERROR_HISTORY.md`).
- **DXS — Developer Experience & Architecture System (`dxs/`, `tools/cli/main.py`):** Live repository doctor (`10/10`), validation (`14/14`), AST boundary enforcement (`6/6` rules), and timed benchmark runner.
- **Dual-Mode Knowledge Vault (`packages/knowledge/`):** Portable in-repo documentation mode (`EAOS_VAULT_PROVIDER=docs`) for public GitHub and enterprise Docker/Linux deployments, plus optional hot-pluggable local Obsidian adapter via `.env`.
- **Live Observability & Production Stack (`platforms/telemetry/`, `infra/`, `observability/`):** Real `/health`, `/ready`, and Prometheus `/metrics` exposition, per-request UUID trace headers, and hardened 10-service `docker-compose.prod.yml` (non-root `Dockerfile.prod`, `no-new-privileges`, `cap_drop: ALL`, Prometheus + Loki + Grafana).

---

## Authoritative Documentation

| Document | Purpose |
| :--- | :--- |
| [ARCHITECTURE_CONSTITUTION.md](ARCHITECTURE_CONSTITUTION.md) | Supreme architectural principles (P1–P12), maturity levels, and Synod BFT rules |
| [docs/SYSTEM_DEFINITION.md](docs/SYSTEM_DEFINITION.md) | System identity, canonical monorepo planes, and operational guarantees |
| [docs/STAKEHOLDER_AND_CUSTOMER_MODEL.md](docs/STAKEHOLDER_AND_CUSTOMER_MODEL.md) | Complete 10-part Stakeholder, Customer, Buyer, RACI & Communication Model |
| [GOVERNANCE.md](GOVERNANCE.md) & [docs/ADR_INDEX.md](docs/ADR_INDEX.md) | Decision hierarchy and Architecture Decision Records (`docs/adr/`) |
| [docs/operations/PRODUCTION_GITHUB_RELEASE_CHECKLIST.md](docs/operations/PRODUCTION_GITHUB_RELEASE_CHECKLIST.md) | Stage 5–6 Production, Docker, Telemetry, and GitHub Release runbook |
| [reports/ARB_AUDIT_REPORT_2026-11-27.md](reports/ARB_AUDIT_REPORT_2026-11-27.md) | Evidence-backed Architecture Review Board (ARB) verification report |
| [CHANGELOG.md](CHANGELOG.md) · [SECURITY.md](SECURITY.md) · [CONTRIBUTING.md](CONTRIBUTING.md) | Release history, security disclosure policy, and contributor quality gates |

---

## Workspace Structure

```text
EAOS/
├── apps/              # Delivery layers: FastAPI Enterprise Gateway (apps/api) & thin UI (apps/aide)
├── dxs/               # Developer Experience System: doctor, validate, diagnose, AST checker
├── kernel/            # Constitutional Amendment Council, Merkle Verifier, BFT Synod protocol
├── packages/          # Hexagonal domain packages (identity, knowledge, governance, evolution, ...)
├── platforms/         # Live telemetry (Prometheus/OTLP), security, resilience adapters
├── infra/             # Hardened Dockerfile.prod & 10-service docker-compose.prod.yml
├── observability/     # Prometheus, Loki, and Grafana datasource provisioning
├── scripts/           # Pre-release readiness verifier & operational utilities
├── tools/             # Unified CLI (tools.cli.main), Enterprise Doctor, chaos/benchmark suites
├── docs/              # System Definition, Stakeholder Model, ADRs, Roadmap, Runbooks
└── tests/             # Contract, unit, governance, vault, identity, and lifecycle test suites
```

---

## Quick Start (Python 3.14 + `uv`)

```bash
# 1. Install locked dependencies
uv sync --frozen --all-groups

# 2. Configure environment (defaults to portable in-repo docs vault)
cp .env.example .env

# 3. Run quality & architecture gates
uv run ruff check .
uv run python -m tools.cli.main validate
uv run python scripts/verify_release_readiness.py

# 4. Run verified test suite
uv run pytest tests/unit/tools/ tests/contract/ tests/test_autonomous_swe_lifecycle.py \
  tests/test_obsidian_vault.py tests/test_identity_package.py dxs/tests/test_cli.py -q

# 5. Start API Gateway locally
uv run uvicorn apps.api.app.main:app --host 127.0.0.1 --port 8000
```

Live endpoints once running:
- Health & Readiness: `http://127.0.0.1:8000/health` · `http://127.0.0.1:8000/ready`
- Prometheus Metrics: `http://127.0.0.1:8000/metrics`
- OpenAPI Docs: `http://127.0.0.1:8000/docs`
- Constitutional Council: `http://127.0.0.1:8000/governance/constitution/council`

---

## License

Licensed under the **Apache License, Version 2.0**. Copyright (c) 2026 EAOS Engineering Team. See [LICENSE](LICENSE) for the full license text.
