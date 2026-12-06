# EAOS Stakeholder & Customer Model

> **Document ID:** `EAOS-DOC-SCM-001`  
> **Status:** ACTIVE (Ratified under `ARCHITECTURE_CONSTITUTION.md` v3.0)  
> **Parent Specification:** [SYSTEM_DEFINITION.md](SYSTEM_DEFINITION.md)  
> **Principle Alignment:** P1 (Purpose First), P2 (Business Before Technology), P6 (Governance as Code), P9 (Evidence-Based Evolution)

---

## Core Principle

A large-scale enterprise technology platform like **EAOS (Enterprise Architecture Operating System)** must not only know who buys the product. It must define **who originates requirements, who controls budget, who makes architectural decisions, who approves compliance, who operates the system, who bears risk, and who is accountable when incidents occur**.

---

## 1. Stakeholder Classification (Project Stakeholders Ecosystem)

The EAOS stakeholder ecosystem is organized into **4 primary classes**:

### 1.1 External Market & Customer Types (12 Canonical Classes)

| # | Customer Class | Role |
| :-: | :--- | :--- |
| 1 | **Individual Customers** | Independent developers, researchers, solo architects |
| 2 | **Business Customers (SMB)** | Small and medium businesses seeking governed automation |
| 3 | **Enterprise Customers** | Large corporations, banks, telecoms, conglomerates |
| 4 | **Government Customers** | Public-sector agencies requiring strict auditability |
| 5 | **Institutional Customers** | Universities, research institutes, hospitals |
| 6 | **Internal Customers** | Internal business units & engineering departments |
| 7 | **End Users** | Direct day-to-day users interacting with EAOS |
| 8 | **Paying Customers** | Entities directly funding contracts or subscriptions |
| 9 | **Strategic Customers** | Anchor organizations co-evolving core platform capabilities |
| 10 | **Channel Partners** | Resellers, system integrators (SIs), consulting firms |
| 11 | **Technology Partners** | Cloud providers, AI model vendors, observability platforms |
| 12 | **OEM / White-label Customers** | Organizations embedding EAOS capabilities under their own brand |

> **Multi-Role Note:** One organization frequently occupies multiple classes simultaneously (e.g., a commercial bank can be an *Enterprise Customer*, *Paying Customer*, and *Strategic Customer* at the same time).

### 1.2 Internal Builders & Delivery Organization (19 Roles — Not Customers)

| Role Group | Primary Accountability |
| :--- | :--- |
| **Investors** | Capital allocation and long-term return governance |
| **Founders** | Supreme product vision, mission, and architectural identity |
| **Board of Directors** | Corporate oversight, fiduciary risk, and strategic approval |
| **Project Sponsor** | Executive funding, charter ownership, cross-org unblocking |
| **Project Manager** | Delivery schedule, risk tracking, milestone coordination |
| **Product Manager** | Problem discovery, PRD, prioritization, outcome metrics |
| **Business Analyst** | Capability mapping, process requirements, acceptance rules |
| **Solution Architect** | End-to-end architecture, ADRs, boundary integrity |
| **Software Engineers** | Core domain, API gateway, DXS, and application delivery |
| **AI/ML Engineers** | Agent workflows, evaluation harnesses, model routing |
| **Security Engineers** | Zero-trust controls, OPA/Rego policies, SAST/supply chain |
| **QA Engineers** | Contract verification, quality gates, regression defense |
| **DevOps / SRE** | CI/CD, Docker/K8s hardening, SLOs, incident rollback |
| **Data Engineers** | Knowledge pipelines, telemetry storage, lineage |
| **UX/UI Designers** | Human Gateway ergonomics (`apps/aide`), workflows |
| **Legal & Compliance** | Licensing, IP boundaries, regulatory alignment |
| **Operations Team** | Production reliability, runbooks, release operations |
| **Customer Success** | Enterprise onboarding, adoption, value realization |
| **Support Team** | Technical triage, SLA resolution, issue escalation |

### 1.3 External Ecosystem Stakeholders

- **Regulators** (industry/data/AI compliance authorities)
- **Auditors** (independent financial, SOC2/ISO, and architecture auditors)
- **Certification Bodies** (ISO 27001, SOC2, industry compliance bodies)
- **Cloud Providers** (AWS, GCP, Azure, sovereign/on-prem providers)
- **Technology Vendors** (database, observability, LLM, and security vendors)
- **Research Institutions** & **Universities**
- **Strategic Alliances** & **Industry Associations**
- **Competitors** (benchmarking and differentiation context)

### 1.4 Strict Distinction of 5 Core Concepts

Do **not** conflate the following roles in requirements, ADRs, or product specifications:

| Concept | Exact Definition | Worked Example (University deploys EAOS) |
| :--- | :--- | :--- |
| **Stakeholder** | Any party influencing or affected by the system | University leadership, IT, faculty, students, regulators |
| **Customer** | Party purchasing or commissioning the system | The University (signing the procurement contract) |
| **User** | Person directly operating or interacting with EAOS | Lecturers, students, lab engineers |
| **Beneficiary** | Group receiving downstream value or outcomes | Research labs and the broader institution |
| **Partner** | External party co-delivering or integrating value | Cloud infrastructure or AI model providers |

---

## 2. Customer Segmentation (EAOS Target Hypothesis)

> **Validation Status:** The segments below represent **working strategic hypotheses** that must be validated against real user discovery and commercial demand — they are **not** completed market research findings.

| Segment | Target Audience | Primary Need | EAOS Core Alignment |
| :--- | :--- | :--- | :--- |
| **Individual** | Developers, Researchers | AI-assisted architecture & engineering | Local CLI (`dxs`), SWE agent, optional Obsidian Vault |
| **SMB** | Small & Medium Businesses | Governed workflow automation | API Gateway, Task Lifecycle, low-ops Docker Compose |
| **Enterprise** | Tech Corps, Banks, Telecoms | Governed Autonomous Operations | 11 Federated Boards, OPA/BFT Council, Merkle audit, SSO/JWT |
| **Government** | Public-sector agencies | Control, traceability, sovereign governance | On-prem `repo-docs` mode, immutable WAL/Merkle logs, zero-trust |
| **Education** | Universities, Research Labs | Executable engineering & research platform | Open modular monorepo, contract tests, DXS diagnostics |
| **Technology Partner** | AI & Cloud Providers | Standardized system integration | Pluggable Hexagonal ports (AI cascade, Knowledge Vault, OTLP) |
| **Internal** | EAOS Core Engineering Team | Self-hosting & evolving EAOS itself | Closed-loop self-healing SWE + `ERROR_HISTORY.md` + CI gates |

---

## 3. Customer Personas (Initial Working Set)

| Persona | Segment | Core Pain Point | Success Signal |
| :--- | :--- | :--- | :--- |
| **Principal / Enterprise Architect** | Enterprise | Architecture docs drift from real code; manual reviews bottleneck teams | Executable rules (`dxs validate`), ADR enforcement, 0 boundary drift |
| **CISO / Security Lead** | Enterprise / Gov | Unchecked AI agents modifying code or leaking credentials/secrets | OPA/Rego policy gates, BFT VETO power, non-root containers, zero secret leaks |
| **Platform / SRE Lead** | Enterprise / SMB | Hard-to-verify releases, silent regressions, opaque runtime failures | `/health`, `/ready`, `/metrics` (Prometheus/Loki/Grafana), atomic rollback |
| **Independent Architect / Researcher** | Individual / Edu | Fragmented local notes vs production-grade reproducible repos | Dual-Mode Vault (private Obsidian locally, portable `repo-docs` on GitHub) |

---

## 4. Enterprise Customer Decision Ecosystem (Buyer Roles)

In enterprise deployments, purchasing is a **multi-actor decision ecosystem**, not a single buyer:

| Buyer Role | Typical Titles | Primary Evaluation Criteria | EAOS Proof Artifact |
| :--- | :--- | :--- | :--- |
| **Economic Buyer** | CEO, CFO, CIO | Strategic value, TCO, ROI, risk reduction | `SYSTEM_DEFINITION.md`, ARB Audit Reports, FinOps visibility |
| **Business Owner / Sponsor** | VP Engineering, BU Head | Business capability delivery, operational velocity | Capability catalog, Roadmap, measurable delivery SLOs |
| **Technical Buyer** | CTO, IT Director, Chief Architect | Architecture purity, extensibility, integration ports | `ARCHITECTURE_CONSTITUTION.md`, ADRs, `dxs validate`, Hexagonal Ports |
| **Security & Compliance** | CISO, Legal, Risk Officer | Zero-trust controls, audit trail, policy enforcement | `SECURITY.md`, OPA/Rego, Merkle Ledger, Constitutional Council VETO |
| **Procurement** | Sourcing, Vendor Management | Pricing, licensing, SLA terms, supply-chain security | `LICENSE`, SBOM/Trivy SAST scans, Release Checklist |
| **Department Managers** | Engineering / Ops Managers | Team productivity, onboarding clarity, maintainability | `ENGINEERING_GUIDE.md`, `CONTRIBUTING.md`, automated CI gates |
| **End Users & Operators** | Engineers, SREs, Analysts | Usability, fast feedback, reliable tooling | `tools.cli.main`, `apps/aide`, live Grafana/Prometheus dashboards |

---

## 5. User Roles & Operators

- **Platform Operator / SRE:** Manages `docker-compose.prod.yml`, secret rotation (`.env.prod`), `/ready` probes, Prometheus/Loki/Grafana alerts, and incident rollbacks.
- **Architect / Governance Reviewer:** Authors ADRs (`docs/adr/`), reviews Constitutional Council deliberations (`/governance/constitution/council/deliberate`), audits 11 Boards (`/governance/boards/audit`).
- **Application / SWE Engineer:** Submits engineering tasks, runs `dxs` diagnostics and contract tests, resolves postmortems in `docs/operations/ERROR_HISTORY.md`.
- **Auditor (Internal / External):** Verifies append-only WAL/Merkle ledger integrity (`/governance/ledger/verify-merkle`) and release evidence (`reports/ARB_AUDIT_REPORT_*.md`).

---

## 6. Beneficiary Groups

- **End Customers of EAOS Adopters:** Benefit from higher software reliability, security compliance, and faster capability delivery.
- **Engineering & Research Organizations:** Retain institutional memory across staff turnover via ADRs and structured postmortems.
- **Executive Leadership & Regulators:** Gain verifiable, evidence-based governance instead of manual self-attestation.

---

## 7. Partner Ecosystem

- **Infrastructure & Cloud Partners:** Container runtimes, Kubernetes, PostgreSQL/pgvector, Redis, Object Storage (MinIO/S3).
- **Observability Partners:** OpenTelemetry, Prometheus, Grafana, Loki.
- **AI Model & Tooling Partners:** Provider-agnostic LLM endpoints (cloud APIs and local Ollama) routed through controlled policy boundaries.
- **Systems Integrators & Channel Partners:** Deploy and customize EAOS capabilities for enterprise and public-sector clients.

---

## 8. Stakeholder Authority Matrix (Mapped to EAOS Governance)

| Decision Domain | Final Authority | Mandatory Veto / Gate | Backing EAOS Mechanism |
| :--- | :--- | :--- | :--- |
| **Constitutional Amendments** | Constitutional Amendment Council (BFT Quorum `>= 3/5`) | `Governance Board`, `Security Board`, OPA/Rego | `ConstitutionalAmendmentCouncil` (`kernel/governance/constitution_amendment.py`) |
| **Architectural Decisions (ADR)** | Architecture Board & Chief Architect | Security Board (if trust boundary affected) | `docs/ADR_INDEX.md`, `docs/adr/ADR-*.md` |
| **Autonomous Code Mutation (SWE)** | Engineering Board / Human Operator | OPA Policy Gate + DXS AST + Pytest + Atomic Rollback | `TaskLifecycleService`, `eaos_swe_agent.py` |
| **Production Release & Tagging** | Release Sponsor & Platform/QA Boards | CI Quality Gates + `verify_release_readiness.py` | `.github/workflows/ci.yml`, `release.yml`, `docker.yml` |
| **Security & Secret Policy** | CISO / Security Board | Zero-Trust Rules & SAST/Trivy | `SECURITY.md`, `.github/workflows/security.yml`, `codeql.yml` |
| **Commercial & Product Scope** | Economic Buyer / Product Manager / Business Board | Legal & Compliance | `docs/ROADMAP.md`, `docs/PROJECT_CONTEXT.md` |

---

## 9. Stakeholder Responsibility Matrix (RACI)

Legend: **R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed.

| Lifecycle Activity | Founders / Sponsor | Product / Business | Architecture Board | Engineering / AI | Security / Compliance | QA / DXS | DevOps / SRE | Customer / End User |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Discovery & Problem Validation** | A | **R** | C | I | I | I | I | C |
| **System Definition & ADR Authoring** | I | C | **A / R** | C | C | C | I | I |
| **Constitutional Amendment (Synod BFT)** | A | C | R | I | **R (VETO)** | R | I | I |
| **Feature & Platform Engineering** | I | C | C | **A / R** | C | C | I | I |
| **Automated Verification & Release Gate** | I | I | C | R | C | **A / R** | R | I |
| **Production Deployment & Rollback** | I | I | I | C | C | C | **A / R** | I |
| **Telemetry Monitoring & Incident Response** | I | I | C | R | C | I | **A / R** | I |
| **Postmortem & Continuous Evolution** | I | C | A | **R** | C | R | R | C |

---

## 10. Stakeholder Communication Model

| Stakeholder Group | Cadence | Primary Channel | Authoritative Artifact | Escalation Path |
| :--- | :--- | :--- | :--- | :--- |
| **Executive / Economic Buyers** | Monthly / Per Release | Architecture Review Summary | `reports/ARB_AUDIT_REPORT_*.md`, `docs/ROADMAP.md` | Project Sponsor → Board of Directors |
| **Architects & Engineering Team** | Continuous / Per PR | GitHub PRs + CI Checks | `docs/ADR_INDEX.md`, `docs/TASK.md`, `dxs validate` | Solution Architect → Architecture Board |
| **Security, CISO & Auditors** | Weekly SAST + Per Release | GitHub Security Tab + Ledger | `SECURITY.md`, `audit_ledger.jsonl`, `verify-merkle` | Security Engineer → CISO / Governance Board |
| **Operations / SRE** | Real-time (24/7) | Prometheus / Grafana / Loki | `/health`, `/ready`, `/metrics`, `ERROR_HISTORY.md` | On-call SRE → Operations Board |
| **Community / External Contributors** | Per PR / Release Tag | GitHub Issues, PRs, Releases | `README.md`, `CONTRIBUTING.md`, Release Notes | Maintainers → Governance Board |
