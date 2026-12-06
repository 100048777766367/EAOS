# Architecture Decision Records (ADR) Index

Authoritative registry of all Architectural Decision Records (ADRs) for the EAOS Monorepo.

> **Single Source of Truth Location:** `docs/adr/`  
> **Governed By:** `ARCHITECTURE_CONSTITUTION.md` v3.0

---

## Active & Historical Architectural Decisions

| ADR ID | Decision Title | Status | Scope / Component | Summary / Impact |
| :--- | :--- | :---: | :--- | :--- |
| **ADR-0001** | [AIDE as a Thin Client Human Gateway](adr/ADR-0001-aide-gateway-boundary.md) | **Accepted** | `apps/aide` ↔ `apps/api` | Khóa AIDE làm Thin Client UI thuần túy, tuyệt đối không chứa backend execution/policy engines. |
| **ADR-001** | [Hexagonal Architecture Standardization](adr/ADR-001-hexagonal-architecture.md) | **Accepted** | Global Architecture | Áp dụng Ports & Adapters cho toàn bộ Monorepo để cách ly `domain/` khỏi hạ tầng bên ngoài. |
| **ADR-002** | [Database Selection & Multi-Model Persistence](adr/ADR-002-database-selection.md) | **Accepted** | `packages/` & `infra/` | Chọn PostgreSQL 16 + `pgvector` làm kho chính, kết hợp Qdrant/Neo4j/MinIO và `InMemory*` fallback. |
| **ADR-0003** | [Capability-Oriented Modular Monolith](adr/ADR-0003-modular-monolith-and-capabilities.md) | **Accepted** | Monorepo (`packages/`, `capabilities/`) | Tổ chức EAOS dạng Modular Monolith theo Capability, mỗi gói có `pyproject.toml` riêng. |
| **ADR-0004** | [Model-Agnostic Multi-Provider AI Cascade](adr/ADR-0004-model-agnostic-ai-cascade.md) | **Accepted** | `platforms/ai/`, `task_lifecycle` | Chuỗi dự phòng Gemini → Groq → OpenRouter → Ollama local; cấm vendor LLM SDK trong `domain/`. |
| **ADR-0005** | [Pluggable Knowledge Vault Port](adr/ADR-0005-pluggable-knowledge-vault.md) | **Accepted** | `packages/knowledge/`, AIDE | Tách `KnowledgeVaultPort`: mặc định `RepoDocsVaultAdapter` cho Public/Enterprise, `ObsidianVaultAdapter` tùy chọn cục bộ. |
| **ADR-006** | [Executable Governance Protocol](adr/ADR-006-executable-governance-protocol.md) | **Accepted** | `apps/api/middleware/`, `eaos_swe_agent.py` | Cưỡng chế OPA/Rego (`NativeRegoCompiler`), append-only WAL, SHA-256 sealing và Splay Cache eviction (PR-1002). |
| **ADR-0007** | [Identity Hexagonal Boundary & Observability](adr/ADR-0007-identity-and-zero-trust-security.md) | **Accepted** | `packages/identity/`, `observability/` | Chuẩn hóa Hexagonal `packages/identity`, Postgres SQLAlchemy thật, `EAOS_JWT_SECRET` prod và Grafana Loki v3. |
| **ADR-0008** | [Autonomous SWE & Self-Learning Postmortem](adr/ADR-0008-autonomous-swe-governance-loop.md) | **Accepted** | `eaos_swe_agent.py`, `ERROR_HISTORY.md` | Vòng đời `EAOS_SWE_Agent` + `GovernancePolicyEnforcer` và cơ chế biến sự cố thành tri thức tự học. |
| **ADR-0009** | [Unified WAL-Backed Gateway Task Lifecycle Router](adr/ADR-0009-unified-wal-task-lifecycle-router.md) | **Accepted** | `apps/api/app/routers/master_routes.py`, `tasks.py` | Hợp nhất Gateway sang router `tasks.py` chạy `TaskLifecycleService` thật (WAL + OPA + SWE + Fix Memory), phê chuẩn bởi Hội đồng BFT (`TX-AMEND-4478E4D2`). |
| **ADR-0010** | [Repair Memory Consolidation & Real DXS Verification](adr/ADR-0010-repair-memory-consolidation-and-dxs-verification.md) | **Accepted** | `packages/memory/`, `.eaos/`, `dxs/self_healing/` | Chuẩn hóa `.eaos/` Fix Memory làm nguồn sự thật duy nhất, deprecate các stub cũ và bật kiểm định `ArchitectureChecker` thật trong `SelfHealingEngine` (`TX-AMEND-78621EB4`). |
| **ADR-0011** | [Autonomous Council Governance & Sprint 1 Closure](adr/ADR-0011-autonomous-council-governance-and-sprint1-closure.md) | **Accepted** | `memory_knowledge.py`, `constitution_amendment.py`, `TASK.md` | Nối luồng tiến hóa L6 trực tiếp vào Hội đồng 5-Board BFT Synod và đóng gói kiểm thử E2E Sprint 1 (`T-009`, `T-010`, `TX-AMEND-08FFFB72`). |
| **ADR-0012** | [Live Runtime Control Plane & Control Room Convergence](adr/ADR-0012-live-runtime-control-plane-convergence.md) | **Accepted** | `runtime/`, `.eaos/runtime/`, `apps/api/app/lifespan.py`, `dashboard.py` | Hiện thực hóa Runtime Control Plane ghi 5 sổ `.eaos/runtime/*.json` ký SHA-256 kèm tự phục hồi, sửa `RuntimeManager`, mở `/v1/runtime/*` và khôi phục Control Room live (`TX-AMEND-8E8177BB`). |
| **ADR-0013** | [Live Digital Twin, Governed Multi-Agent Execution & Autonomous Loop Convergence](adr/ADR-0013-live-twin-governed-agents-autonomous-convergence.md) | **Accepted** | `digitaltwin/`, `agents/`, `apps/api/app/routers/{agents,digital_twin,tasks}.py`, `packages/{reflection,learning,autonomous}/`, `kernel/runtime/` | Kết nối Digital Twin live vào `.eaos/runtime/` + `/v1/digital-twin/*`, thay stub `/v1/agents/execute` bằng OPA + lifecycle + SHA3-256 proof, khép kín 9 chặng Autonomous Loop thật, sửa deadlock WebSocket task và đồng bộ Capability Contracts (`TX-AMEND-6D962E7F`). |
| **ADR-0014** | [Executable Computational Governance & Live Policy-as-Code Enforcement Engine](adr/ADR-0014-executable-computational-governance-engine.md) | **Accepted** | `packages/evolution/infrastructure/rego_compiler.py`, `packages/policy_engine/`, `policies/`, `apps/api/middleware/policy_middleware.py`, `apps/api/app/routers/governance.py` | Hiện thực hóa bộ biên dịch OPA Rego chuẩn (`allow`/`deny` blocks, `!=`, fail-closed), `ComputationalPolicyBundleService` ký SHA-256 trên 7 miền chính sách + hot-reload, cổng ingress fail-closed tại `PolicyEnforcementMiddleware` và API `/governance/policies*` (`TX-AMEND-36A655E8`). |
| **ADR-0015** | [Executable Knowledge Architecture — Live Enterprise Knowledge Graph & Hybrid RRF Search](adr/ADR-0015-executable-knowledge-graph-and-hybrid-rrf-search.md) | **Accepted** | `packages/knowledge_graph/`, `packages/memory/infrastructure/hybrid_graph_vector.py`, `apps/api/app/routers/knowledge.py`, `apps/api/app/container.py` | Thay toàn bộ mock Knowledge Graph & Hybrid Search bằng `EnterpriseKnowledgeGraphBuilder` chiếu đồ thị thực từ Hiến pháp, ADR, 7 miền Policy, dịch vụ runtime, gói domain, capability, Fix Memory kèm BFS lineage đa chặng và truy vấn lai TF-IDF + Graph RRF (`TX-AMEND-DD8918E8`). |
| **ADR-0016** | [Zero-Fake Security Cryptography, Live Telemetry, Semantic AI Drift, Resilience & DXS Strict Typing](adr/ADR-0016-zero-fake-crypto-telemetry-ai-drift-and-dxs-typing.md) | **Accepted** | `dxs/{engineering,evidence,policies}/`, `tools/chaos/`, `kernel/events/stream_replay.py`, `platforms/{security,telemetry,performance}/`, `packages/intelligence/infrastructure/` | Xóa 64 lỗi strict MyPy DXS (17 tệp), thay stub Chaos/Event Replay/Crypto (`QuantumEnvelope`, `VaultEphemeral`, `PostQuantumSigner`)/OTLP/Fitness/AsyncConcurrency/Semantic AI Drift & FinOps SLA Router bằng thực thi thật có chứng thực SHA-256/SHA3-256 (`TX-AMEND-888AD592`, `TX-EVO-D7B825FC`). |
| **ADR-0042** | [Temporary Namespace Compatibility Shims](adr/ADR-0042_temporary_namespace_compatibility_shims.md) | **Closed** | Legacy Migration | Hoàn tất di trú namespace về `packages.governance` và xóa toàn bộ shim tương thích cũ. |

---

## Governance & Proposal Process

1. All new architectural proposals must be created inside `docs/adr/` using `ADR-XXXX-<short-descriptive-name>.md`.
2. Every ADR must specify `Metadata` (`ID`, `Status`, `Scope`), `Context`, `Decision`, `Consequences`, and `Verification`.
3. Updating or superseding an accepted decision requires ARB review or Synod BFT consensus.
