# EAOS System Definition

> **Document ID:** `EAOS-DOC-SYSDEF-001`  
> **System:** Enterprise Architecture Operating System (EAOS)  
> **Version:** 3.0 (Centennial Evolutionary Baseline)  
> **Status:** ACTIVE  
> **Supreme Authority:** [ARCHITECTURE_CONSTITUTION.md](../ARCHITECTURE_CONSTITUTION.md)  
> **Companion Model:** [STAKEHOLDER_AND_CUSTOMER_MODEL.md](STAKEHOLDER_AND_CUSTOMER_MODEL.md)

---

## 1. System Identity & Purpose

**EAOS (Enterprise Architecture Operating System)** is an AI-native, executable enterprise architecture platform that converts architectural principles, governance policies, and operational runbooks from passive documents into verifiable software gates.

### Core Closed Cybernetic Loop (Constitution v3.0)

```text
Purpose -> Strategy -> Capability -> Architecture -> Engineering
-> Implementation -> Execution -> Observation -> Evidence -> Evolution
```

---

## 2. Authoritative Hierarchy

1. [ARCHITECTURE_CONSTITUTION.md](../ARCHITECTURE_CONSTITUTION.md) — Supreme Law (P1–P12, Synod BFT rules)
2. [GOVERNANCE.md](../GOVERNANCE.md) & [docs/ADR_INDEX.md](ADR_INDEX.md) — Executable Governance & Architectural Decision Records
3. [docs/SYSTEM_DEFINITION.md](SYSTEM_DEFINITION.md) & [docs/STAKEHOLDER_AND_CUSTOMER_MODEL.md](STAKEHOLDER_AND_CUSTOMER_MODEL.md) — System Boundary, Stakeholder & Accountability Model
4. [ENGINEERING_GUIDE.md](../ENGINEERING_GUIDE.md) & [CONTRIBUTING.md](../CONTRIBUTING.md) — Engineering Standards & Verification Gates
5. Implementation Code & Cryptographic Evidence Ledgers

---

## 3. Canonical System Planes (Hexagonal Monorepo)

| Plane | Path | Responsibility |
| :--- | :--- | :--- |
| **Constitutional Kernel** | `kernel/` | Constitutional Amendment Council (5-Board + OPA + BFT Synod), SHA-256 Merkle Ledger Verifier, Federation protocols |
| **Domain Capability Packages** | `packages/` | Isolated business & platform capabilities (`identity`, `knowledge`, `governance`, `evolution`, `learning`, `reflection`, `autonomous`, etc.) |
| **Delivery Applications** | `apps/` | Thin Human Gateway client (`apps/aide`) and FastAPI Enterprise API Gateway (`apps/api`) |
| **Developer Experience System** | `dxs/` | Repository doctor, validation, architecture AST boundary checker, deterministic self-healing |
| **Platform & Observability** | `platforms/`, `observability/` | Live Prometheus telemetry (`TelemetryService`), request tracing middleware, Loki/Grafana/Prometheus configs |
| **Production Infrastructure** | `infra/`, `scripts/`, `tools/` | Hardened non-root `Dockerfile.prod`, 10-service `docker-compose.prod.yml`, real CLI & release readiness verifier |

---

## 4. Public Enterprise vs. Local Workstation Separation

EAOS enforces strict separation between public/enterprise deliverables and private workstation tooling:

- **Knowledge Vault (`ADR-0005`):** Defaults to portable in-repo documentation (`EAOS_VAULT_PROVIDER=docs`, reading `ARCHITECTURE_CONSTITUTION.md` and `docs/adr/`). Optional personal Obsidian vaults are plugged in exclusively through gitignored local `.env` variables.
- **Git & Container Hygiene:** Local backups, experimental lab branches, runtime logs, and `.env` secrets are excluded from public commits and production container images via `.gitignore`, `.dockerignore`, and `scripts/verify_release_readiness.py`.

---

## 5. Stakeholder & Customer Ecosystem (Official Summary)

EAOS governs not only technical architecture, but the **entire Project Stakeholders Ecosystem** across three macro groups: **buyers, users/operators, and builders/external authorities**.

- **12 Customer Classes:** Individual, Business (SMB), Enterprise, Government, Institutional, Internal, End Users, Paying, Strategic, Channel Partners, Technology Partners, and OEM/White-label Customers.
- **Enterprise Decision Ecosystem:** Multi-role buying committee spanning Economic Buyer (CEO/CFO/CIO), Business Owner/Sponsor, Technical Buyer (CTO/Architect), Security & Compliance (CISO/Legal/Risk), Procurement, Department Managers, and End Users/Operators.
- **5 Non-Interchangeable Role Definitions:** Strict distinction between **Stakeholder**, **Customer**, **User**, **Beneficiary**, and **Partner**.
- **Accountability & Veto Governance:** Mapped directly onto the 11 Federated Governance Boards, the 5-Board Constitutional Amendment Council (`Governance` and `Security` hold hard VETO rights), and the project RACI matrix.

For the full 10-part classification, personas, buyer criteria, RACI matrix, and communication model, see the authoritative companion specification: **[docs/STAKEHOLDER_AND_CUSTOMER_MODEL.md](STAKEHOLDER_AND_CUSTOMER_MODEL.md)**.

---

## 6. Verified Operational Guarantees

- **Autonomous SWE Self-Healing Loop:** `ACCEPTED -> PLANNING -> AUTHORIZATION -> EXECUTING -> VERIFYING -> (DIAGNOSING + ErrorHistoryStore -> REPAIRING) x 3 -> COMPLETED / ROLLING_BACK -> FAILED`.
- **Zero-Fake Verification:** Real OPA/Rego policy evaluation (`NativeRegoCompiler`), real SHA-256 Merkle chain tamper detection, real 11-board workspace evidence audit, and real Prometheus `/metrics` + `/health` + `/ready` probes.
- **Release Gate Enforcement:** Every release candidate must pass `ruff check .`, `mypy --strict`, `python -m tools.cli.main validate`, verified `pytest` suites, `docker compose config --quiet`, and `python scripts/verify_release_readiness.py`.
