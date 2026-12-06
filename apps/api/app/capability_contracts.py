"""Authoritative Gateway capability contract discovery registry."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

CapabilityStatus = Literal["available", "degraded", "unavailable", "contract_gap"]
CapabilityTransport = Literal["http", "websocket", "internal"]
CapabilityOperation = Literal["read", "write", "execute", "events", "observe"]


class CapabilityEndpoint(BaseModel):
    """Discovery metadata for an existing Gateway endpoint."""

    model_config = ConfigDict(frozen=True)

    method: str
    path: str
    transport: CapabilityTransport = "http"


class GatewayCapabilityContract(BaseModel):
    """Discovery-only metadata for an EAOS capability contract."""

    model_config = ConfigDict(frozen=True)

    capability_id: str
    name: str
    version: str = "1"
    owner: str
    status: CapabilityStatus
    description: str
    transport: tuple[CapabilityTransport, ...]
    endpoints: tuple[CapabilityEndpoint, ...] = Field(default_factory=tuple)
    operations: tuple[CapabilityOperation, ...] = Field(default_factory=tuple)
    evidence_supported: bool = False
    governance_supported: bool = False
    verification_supported: bool = False
    correlation_supported: bool = False
    dependencies: tuple[str, ...] = Field(default_factory=tuple)
    metadata: dict[str, Any] = Field(default_factory=dict)


CAPABILITY_CONTRACTS: tuple[GatewayCapabilityContract, ...] = (
    GatewayCapabilityContract(
        capability_id="identity.management",
        name="Identity & RBAC Management",
        owner="apps.api.routers.identity",
        status="available",
        description="User registration, PBKDF2 hashing, HMAC JWT auth, and role-based access control.",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="POST", path="/v1/identity/register"),
            CapabilityEndpoint(method="POST", path="/v1/identity/login"),
            CapabilityEndpoint(method="GET", path="/v1/identity/me"),
            CapabilityEndpoint(method="GET", path="/v1/identity/users"),
        ),
        operations=("write", "read"),
        evidence_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="gateway.health",
        name="Gateway Health",
        owner="apps.api.routers.health",
        status="available",
        description="Observed API Gateway process health contract.",
        transport=("http",),
        endpoints=(CapabilityEndpoint(method="GET", path="/health"),),
        operations=("observe", "read"),
    ),
    GatewayCapabilityContract(
        capability_id="capability.discovery",
        name="Capability Discovery",
        owner="apps.api.routers.capability_runtime",
        status="available",
        description="Explicit Gateway registry of existing EAOS capability contracts and gaps.",
        transport=("http",),
        endpoints=(CapabilityEndpoint(method="GET", path="/v1/capabilities"),),
        operations=("read",),
    ),
    GatewayCapabilityContract(
        capability_id="task.lifecycle",
        name="Task Lifecycle",
        owner="apps.api.task_lifecycle",
        status="available",
        description="Gateway-owned governed task submission, status, lifecycle events, and terminal states.",
        transport=("http", "websocket"),
        endpoints=(
            CapabilityEndpoint(method="POST", path="/api/v1/control/execute"),
            CapabilityEndpoint(method="GET", path="/api/v1/tasks/{task_id}"),
            CapabilityEndpoint(
                method="WEBSOCKET",
                path="/api/v1/tasks/{task_id}/events",
                transport="websocket",
            ),
        ),
        operations=("execute", "read", "events"),
        evidence_supported=True,
        governance_supported=True,
        verification_supported=True,
        correlation_supported=True,
        dependencies=("governance.policy",),
        metadata={
            "lifecycle_states": [
                "accepted",
                "planning",
                "executing",
                "verifying",
                "completed",
                "failed",
                "denied",
            ]
        },
    ),
    GatewayCapabilityContract(
        capability_id="governance.policy",
        name="Executable Computational Governance & Policy Engine",
        owner="apps.api.routers.governance",
        status="available",
        description="Live compiled Policy-as-Code bundle (7 YAML domains + OPA Rego), hot-reload, and ingress guard (ADR-0014).",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="GET", path="/governance/policies"),
            CapabilityEndpoint(method="POST", path="/governance/policy/reload"),
            CapabilityEndpoint(method="POST", path="/governance/policies/evaluate/{policy_name}"),
            CapabilityEndpoint(method="GET", path="/governance/rules/evaluate"),
            CapabilityEndpoint(method="POST", path="/governance/opa/evaluate"),
            CapabilityEndpoint(method="POST", path="/governance/rego/compile-eval"),
        ),
        operations=("execute", "read"),
        evidence_supported=True,
        governance_supported=True,
        verification_supported=True,
        correlation_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="evidence.ledger",
        name="Evidence Ledger Verification",
        owner="apps.api.routers.governance",
        status="available",
        description="Gateway contract for ledger/Merkle evidence verification.",
        transport=("http",),
        endpoints=(CapabilityEndpoint(method="POST", path="/governance/ledger/verify-merkle"),),
        operations=("read", "execute"),
        evidence_supported=True,
        verification_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="knowledge.graph",
        name="Executable Enterprise Knowledge Graph & Vault",
        owner="apps.api.routers.knowledge, apps.api.routers.knowledge_vault",
        status="available",
        description="Live multi-layer Enterprise Knowledge Graph (ADRs, Policies, Services, Domains, Capabilities, Fix Memory), multi-hop BFS lineage, and Pluggable Vault (ADR-0005/ADR-0015).",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="POST", path="/knowledge"),
            CapabilityEndpoint(method="GET", path="/v1/knowledge/topology"),
            CapabilityEndpoint(method="GET", path="/v1/knowledge/graph/{graph_id}"),
            CapabilityEndpoint(method="POST", path="/v1/knowledge/graph/sync"),
            CapabilityEndpoint(method="POST", path="/v1/knowledge/graph/ingest"),
            CapabilityEndpoint(method="GET", path="/v1/knowledge/nodes/{category}"),
            CapabilityEndpoint(method="GET", path="/v1/knowledge/lineage/{node_id}"),
            CapabilityEndpoint(method="GET", path="/v1/knowledge/health"),
            CapabilityEndpoint(method="GET", path="/v1/knowledge/vault/status"),
            CapabilityEndpoint(method="GET", path="/v1/knowledge/vault/adrs"),
            CapabilityEndpoint(method="POST", path="/v1/knowledge/vault/export-evidence"),
        ),
        operations=("read", "write", "execute"),
        evidence_supported=True,
        governance_supported=True,
        verification_supported=True,
        dependencies=("governance.policy", "runtime.control_plane"),
    ),
    GatewayCapabilityContract(
        capability_id="memory.knowledge",
        name="Memory and Knowledge Search",
        owner="apps.api.routers.memory_knowledge",
        status="available",
        description="Gateway contracts for memory listing/storage, hybrid search, and `.eaos/` Fix Memory.",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="GET", path="/v1/memory"),
            CapabilityEndpoint(method="POST", path="/v1/memory/store"),
            CapabilityEndpoint(method="POST", path="/memory/hybrid-search"),
            CapabilityEndpoint(method="GET", path="/v1/memory/fixes"),
            CapabilityEndpoint(method="POST", path="/v1/memory/fixes/consult"),
            CapabilityEndpoint(method="GET", path="/v1/memory/fixes/graph"),
            CapabilityEndpoint(method="GET", path="/v1/memory/fixes/events"),
            CapabilityEndpoint(method="POST", path="/v1/memory/fixes/review/{task_id}"),
            CapabilityEndpoint(method="POST", path="/v1/memory/fixes/review/{task_id}/deliberate"),
        ),
        operations=("read", "write", "execute"),
        evidence_supported=True,
        governance_supported=True,
        verification_supported=True,
        correlation_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="runtime.control_plane",
        name="Live Runtime Control Plane",
        owner="apps.api.routers.runtime_control",
        status="available",
        description="Live introspection, SHA-256 verification, and deterministic recovery of `.eaos/runtime/*.json` (ADR-0012).",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="GET", path="/v1/runtime/snapshot"),
            CapabilityEndpoint(method="GET", path="/v1/runtime/state"),
            CapabilityEndpoint(method="GET", path="/v1/runtime/endpoints"),
            CapabilityEndpoint(method="GET", path="/v1/runtime/services"),
            CapabilityEndpoint(method="GET", path="/v1/runtime/processes"),
            CapabilityEndpoint(method="GET", path="/v1/runtime/health"),
            CapabilityEndpoint(method="GET", path="/v1/runtime/verify"),
            CapabilityEndpoint(method="POST", path="/v1/runtime/refresh"),
            CapabilityEndpoint(method="POST", path="/v1/runtime/recover"),
        ),
        operations=("observe", "read", "execute"),
        evidence_supported=True,
        verification_supported=True,
        correlation_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="governance.council",
        name="5-Board Constitutional Amendment Council (BFT Synod)",
        owner="apps.api.routers.governance",
        status="available",
        description="Autonomous 11-Board audit and 5-Board OPA/BFT Synod deliberation for L6 decisions (ADR-0011).",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="GET", path="/governance/boards/audit"),
            CapabilityEndpoint(method="GET", path="/governance/constitution/council"),
            CapabilityEndpoint(method="POST", path="/governance/constitution/council/deliberate"),
        ),
        operations=("read", "execute"),
        evidence_supported=True,
        governance_supported=True,
        verification_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="telemetry.observation",
        name="Telemetry Observation",
        owner="apps.api.routers.telemetry_performance",
        status="available",
        description="Gateway telemetry ingest, OTLP export, and telemetry-fitness evaluation contracts.",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="POST", path="/telemetry/ingest"),
            CapabilityEndpoint(method="POST", path="/telemetry/otlp/export-span"),
            CapabilityEndpoint(method="POST", path="/telemetry/fitness-bridge/eval"),
        ),
        operations=("write", "execute"),
        verification_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="runtime.sandbox",
        name="Runtime Sandbox Execution",
        owner="apps.api.routers.autonomous",
        status="available",
        description="Existing Gateway sandbox execution contract; AIDE must not call it as local execution.",
        transport=("http",),
        endpoints=(CapabilityEndpoint(method="POST", path="/sandbox/wasm/execute"),),
        operations=("execute",),
        verification_supported=True,
        metadata={"aide_exposure": "not_exposed"},
    ),
    GatewayCapabilityContract(
        capability_id="orchestration.autonomous",
        name="Autonomous Orchestration",
        owner="apps.api.routers.autonomous",
        status="available",
        description="Existing autonomous loop contract owned by the Gateway and packages/autonomous.",
        transport=("http",),
        endpoints=(CapabilityEndpoint(method="POST", path="/autonomous/run-cycle"),),
        operations=("execute",),
        governance_supported=True,
        verification_supported=True,
        metadata={"aide_exposure": "not_exposed"},
    ),
    GatewayCapabilityContract(
        capability_id="security.controls",
        name="Security Controls",
        owner="apps.api.routers.security",
        status="available",
        description="Existing Gateway security controls and quantum signing contracts.",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="POST", path="/security/quantum/encrypt-envelope"),
            CapabilityEndpoint(method="POST", path="/security/vault/rotate-secret"),
            CapabilityEndpoint(method="POST", path="/security/zkp/attest-proof"),
        ),
        operations=("read", "execute", "write"),
        governance_supported=True,
        metadata={"aide_exposure": "not_exposed"},
    ),
    GatewayCapabilityContract(
        capability_id="federation.registry",
        name="Federation Registry",
        owner="apps.api.routers.federation",
        status="available",
        description="Existing Gateway federation router and synod consensus contracts.",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="GET", path="/federation/members"),
            CapabilityEndpoint(method="POST", path="/federation/raft/propose"),
            CapabilityEndpoint(method="POST", path="/federation/synod/vote-bft"),
        ),
        operations=("read", "write", "execute"),
        metadata={"aide_exposure": "not_exposed"},
    ),
    GatewayCapabilityContract(
        capability_id="tenancy.registry",
        name="Tenancy Registry",
        owner="apps.api.routers.tenancy",
        status="available",
        description="Existing Gateway tenancy router and tenant metering guard contracts.",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="POST", path="/tenancy/rls/apply-context"),
            CapabilityEndpoint(method="POST", path="/tenancy/metering/enforce"),
        ),
        operations=("read", "write", "execute"),
        governance_supported=True,
        metadata={"aide_exposure": "not_exposed"},
    ),
    GatewayCapabilityContract(
        capability_id="notification.service",
        name="Notifications Capability",
        owner="apps.api.routers.notifications",
        status="available",
        description="Unified dispatching for Email, SMS, Webhook, and In-App notifications.",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="POST", path="/v1/notifications/send"),
            CapabilityEndpoint(method="GET", path="/v1/notifications"),
        ),
        operations=("write", "read"),
        evidence_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="billing.core",
        name="Billing & Invoicing",
        owner="apps.api.routers.billing",
        status="available",
        description="Core financial invoicing, payment processing, and ledger tracking.",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="POST", path="/v1/billing/invoices"),
            CapabilityEndpoint(method="GET", path="/v1/billing/invoices"),
        ),
        operations=("write", "read"),
        evidence_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="analytics.engine",
        name="Analytics & Metrics",
        owner="apps.api.routers.analytics",
        status="available",
        description="Enterprise business metric tracking and statistical aggregations.",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="POST", path="/v1/analytics/events"),
            CapabilityEndpoint(method="GET", path="/v1/analytics/metrics/{metric_name}"),
        ),
        operations=("write", "read"),
        verification_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="crm.core",
        name="CRM Lead Management",
        owner="apps.api.routers.crm",
        status="available",
        description="Customer relationship and sales lead ingestion capability.",
        transport=("http",),
        endpoints=(CapabilityEndpoint(method="POST", path="/v1/crm/leads/ingest"),),
        operations=("write",),
        evidence_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="finance.core",
        name="Finance Ledger",
        owner="apps.api.routers.finance",
        status="available",
        description="Financial transaction recording and ledger accounting.",
        transport=("http",),
        endpoints=(CapabilityEndpoint(method="POST", path="/v1/finance/ledger/record"),),
        operations=("write",),
        evidence_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="marketing.core",
        name="Marketing Research",
        owner="apps.api.routers.marketing",
        status="available",
        description="SEO keyword research and marketing workflow automation.",
        transport=("http",),
        endpoints=(CapabilityEndpoint(method="POST", path="/v1/marketing/keywords/research"),),
        operations=("write", "read"),
    ),
    GatewayCapabilityContract(
        capability_id="sales.core",
        name="Sales Order Processing",
        owner="apps.api.routers.sales",
        status="available",
        description="Digital product checkout and order execution.",
        transport=("http",),
        endpoints=(CapabilityEndpoint(method="POST", path="/v1/sales/orders/process"),),
        operations=("write",),
        evidence_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="workspace.fs",
        name="Workspace Filesystem",
        owner="apps.api.routers.workspace_fs",
        status="available",
        description="High-performance, secure workspace file scanning, reading, and writing.",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="GET", path="/v1/workspace/files"),
            CapabilityEndpoint(method="GET", path="/v1/workspace/file-content"),
            CapabilityEndpoint(method="POST", path="/v1/workspace/file-content"),
        ),
        operations=("read", "write"),
    ),
    GatewayCapabilityContract(
        capability_id="digital_twin.dxs",
        name="DXS Developer Experience System",
        owner="apps.api.routers.dxs_router",
        status="available",
        description="DXS Repository Doctor, Self-Healing, and Architecture Scaffolding Contracts.",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="GET", path="/v1/dxs/doctor"),
            CapabilityEndpoint(method="GET", path="/v1/dxs/health"),
            CapabilityEndpoint(method="POST", path="/v1/dxs/self-healing/execute"),
            CapabilityEndpoint(method="POST", path="/v1/dxs/scaffold"),
        ),
        operations=("read", "execute", "write"),
        evidence_supported=True,
        verification_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="agents.execution",
        name="Governed AI Agent Registry & Swarm Execution",
        owner="apps.api.routers.agents",
        status="available",
        description="OPA-guarded multi-agent execution, lifecycle tracking, Fix Memory attribution, and 5-agent Swarm (ADR-0013).",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="GET", path="/v1/agents"),
            CapabilityEndpoint(method="GET", path="/v1/agents/performance"),
            CapabilityEndpoint(method="GET", path="/v1/agents/execute"),
            CapabilityEndpoint(method="POST", path="/v1/agents/execute"),
            CapabilityEndpoint(method="POST", path="/v1/agents/swarm/execute"),
        ),
        operations=("read", "execute"),
        evidence_supported=True,
        governance_supported=True,
        verification_supported=True,
    ),
    GatewayCapabilityContract(
        capability_id="digital_twin.enterprise",
        name="Live Enterprise Digital Twin",
        owner="apps.api.routers.digital_twin",
        status="available",
        description="Live runtime-projected Digital Twin state, Fix-Memory-grounded what-if simulation, and Fix Graph (ADR-0013).",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="GET", path="/v1/digital-twin/state"),
            CapabilityEndpoint(method="POST", path="/v1/digital-twin/simulate"),
            CapabilityEndpoint(method="GET", path="/v1/digital-twin/components/{component}/history"),
            CapabilityEndpoint(method="GET", path="/v1/digital-twin/graph"),
        ),
        operations=("observe", "read", "execute"),
        evidence_supported=True,
        verification_supported=True,
        dependencies=("runtime.control_plane", "memory.knowledge"),
    ),
    GatewayCapabilityContract(
        capability_id="self_healing.loop",
        name="Self-Healing Loop",
        owner="apps.api.routers.tasks, apps.api.routers.dxs_router",
        status="available",
        description="Bounded 3-cycle SWE self-healing convergence, atomic rollback, and DXS evidence-backed repair (ADR-0010/ADR-0013).",
        transport=("http",),
        endpoints=(
            CapabilityEndpoint(method="GET", path="/api/v1/self-healing/{task_id}"),
            CapabilityEndpoint(method="POST", path="/api/v1/self-healing/advance/{task_id}"),
            CapabilityEndpoint(method="POST", path="/v1/dxs/self-healing/execute"),
        ),
        operations=("read", "execute"),
        evidence_supported=True,
        governance_supported=True,
        verification_supported=True,
        dependencies=("runtime.sandbox", "memory.knowledge"),
    ),
    GatewayCapabilityContract(
        capability_id="spatial.future_interface",
        name="Future Spatial / 3D Interface",
        owner="future EAOS interface clients",
        status="contract_gap",
        description="No stable spatial/3D Gateway capability contract is present in this repository phase.",
        transport=("internal",),
        endpoints=(),
        operations=("read",),
        metadata={"aide_exposure": "not_exposed"},
    ),
)


def list_capability_contracts() -> list[GatewayCapabilityContract]:
    """Return explicit Gateway capability contracts and documented gaps."""
    return list(CAPABILITY_CONTRACTS)
