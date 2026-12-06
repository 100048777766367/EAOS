"""Application Singletons Container for apps/api."""

import os
from pathlib import Path
from typing import Any

from apps.api.app.capability_contracts import list_capability_contracts
from apps.api.middleware.rate_limiter import TokenBucketRateLimiter
from engine.sandbox.wasm_runtime import WASMSandboxRuntime
from kernel.events.event_bus import EventBus
from kernel.events.schema_registry import EventSchemaRegistryVerifier
from kernel.registry.enterprise_registry import EnterpriseRegistry
from packages.agent.infrastructure.adapters import InMemoryAgentRegistry
from packages.analytics.application.container import AnalyticsContainer
from packages.autonomous.infrastructure.adapters import (
    InMemoryAutonomousRepository,
    PostgresAutonomousRepository,
)
from packages.billing.application.container import BillingContainer
from packages.capability.domain.models import BusinessCapability
from packages.capability.infrastructure.adapters import InMemoryCapabilityRegistry
from packages.civilization.infrastructure.adapters import InMemoryCivilizationRegistry
from packages.evolution.domain.governance import EvolutionGovernanceCouncil
from packages.evolution.infrastructure.adapters import (
    InMemoryEvolutionRepository,
    PostgresEvolutionRepository,
)
from packages.evolution.infrastructure.rego_compiler import NativeRegoCompiler
from packages.exchange.infrastructure.adapters import InMemoryEcosystemEventMesh
from packages.federation.infrastructure.adapters import InMemoryFederationRegistry
from packages.identity.adapters.in_memory_repo import InMemoryUserRepository
from packages.identity.adapters.postgres_repo import PostgresUserRepository
from packages.identity.composition import create_identity_container
from packages.intelligence.infrastructure.adapters import InMemoryIntelligenceRegistry
from packages.knowledge.domain.splay_rwlock import AsyncRWLockSplayCache
from packages.knowledge.infrastructure.adapters import (
    PostgresKnowledgeRepository,
    SplayCacheKnowledgeRepository,
)
from packages.knowledge_graph.infrastructure.adapters import (
    InMemoryKnowledgeGraphAdapter,
)
from packages.knowledge_graph.infrastructure.enterprise_graph_builder import (
    EnterpriseKnowledgeGraphBuilder,
)
from packages.learning.infrastructure.adapters import InMemoryExperienceRepository
from packages.marketplace.infrastructure.adapters import InMemoryMarketplace
from packages.memory.application.fix_knowledge_service import FixKnowledgeService
from packages.memory.infrastructure.hybrid_graph_vector import (
    HybridGraphVectorRetriever,
    HybridSearchResult,
)
from packages.memory.infrastructure.repository import InMemoryMemoryRepository
from packages.notifications.application.container import NotificationContainer
from packages.policy_engine.infrastructure.policy_bundle import (
    ComputationalPolicyBundleService,
)
from packages.policy_engine.infrastructure.rules_evaluator import (
    LocalRulesEvaluatorEngine,
)
from packages.prediction.infrastructure.adapters import InMemoryPredictionRepository
from packages.reflection.infrastructure.adapters import InMemoryReflectionRepository
from packages.self_rewrite.infrastructure.adapters import InMemorySelfRewriteRepository
from packages.simulation.infrastructure.adapters import InMemorySimulationRepository
from packages.specification.infrastructure.adapters import InMemorySpecificationRegistry
from packages.tenancy.infrastructure.adapters import InMemoryTenantRegistry
from packages.tenancy.infrastructure.rls_adapter import PostgresRLSAdapter
from packages.workflow.infrastructure.adapters import InMemoryWorkflowRegistry
from platforms.resilience.engine import IdempotencyService
from platforms.security.cloudflare_waf_driver import CloudflareWAFDriver
from platforms.security.quantum_envelope import QuantumEnvelopeEncryptionEngine
from platforms.security.wazuh_mtls_adapter import WazuhMTLSSyslogAdapter
from platforms.telemetry.observability import TelemetryService
from platforms.telemetry.otlp_exporter import OpenTelemetryOTLPExporter
from tools.chaos.chaos_daemon import AutomatedChaosDaemon
from tools.graph.system_integration_auditor import SystemIntegrationAuditor

ROOT_PATH = Path(__file__).resolve().parents[3]


class KnowledgeGraphAdapter(InMemoryKnowledgeGraphAdapter):
    """Adapter supporting graph ID lookup and live RRF Hybrid Graph-Vector search (ADR-0015)."""

    def __init__(self, root_dir: Path | None = None) -> None:
        super().__init__()
        self._retriever = HybridGraphVectorRetriever(root_dir=root_dir or ROOT_PATH)
        self._graph_synced = False

    def bind_graph_builder(self, builder: EnterpriseKnowledgeGraphBuilder) -> None:
        self._builder: EnterpriseKnowledgeGraphBuilder | None = builder

    def index_artifact(
        self,
        *,
        item_id: str,
        content: str,
        source_type: str = "knowledge_artifact",
        neighbors: list[str] | tuple[str, ...] = (),
    ) -> None:
        self._retriever.index_document(
            item_id=item_id,
            content=content,
            source_type=source_type,
            neighbors=neighbors,
        )

    def refresh_hybrid_index(self) -> None:
        builder = getattr(self, "_builder", None)
        if builder is not None:
            topo = builder.get_topology_payload("GLOBAL-GRAPH")
            self._retriever.sync_from_graph(
                topo["nodes"], topo["relationships"]
            )
            self._graph_synced = True

    def hybrid_search(self, query: str, top_k: int = 5) -> list[HybridSearchResult]:
        if not self._graph_synced:
            self.refresh_hybrid_index()
        return self._retriever.hybrid_search(query=query, top_k=top_k)


class SelfRewriteRepoAdapter(InMemorySelfRewriteRepository):
    """Adapter supporting self-rewrite repository and WASM sandbox execution."""

    def __init__(self) -> None:
        super().__init__()
        self._sandbox = WASMSandboxRuntime()

    def execute_isolated_patch(self, patch_code: str, memory_limit_mb: int = 128) -> Any:
        return self._sandbox.execute_isolated_patch(
            patch_code=patch_code, memory_limit_mb=memory_limit_mb
        )


policy_evaluator = NativeRegoCompiler()
policy_bundle_service = ComputationalPolicyBundleService(
    root_dir=ROOT_PATH,
    compiler=policy_evaluator,
)
local_rules_evaluator = LocalRulesEvaluatorEngine(root_dir=ROOT_PATH)
knowledge_graph_adapter = KnowledgeGraphAdapter(root_dir=ROOT_PATH)
self_rewrite_repo = SelfRewriteRepoAdapter()

global_waf_driver = CloudflareWAFDriver()
global_rate_limiter = TokenBucketRateLimiter(capacity=5, refill_rate=0.5)
global_splay_cache = AsyncRWLockSplayCache(max_capacity=1000)
global_syslog_adapter = WazuhMTLSSyslogAdapter()

rls_adapter = PostgresRLSAdapter()
quantum_engine = QuantumEnvelopeEncryptionEngine()
otlp_exporter = OpenTelemetryOTLPExporter()
schema_verifier = EventSchemaRegistryVerifier()
chaos_daemon = AutomatedChaosDaemon()
integration_auditor = SystemIntegrationAuditor(ROOT_PATH)

enterprise_registry = EnterpriseRegistry()
federation_registry = InMemoryFederationRegistry()
tenant_registry = InMemoryTenantRegistry()
event_mesh_exchange = InMemoryEcosystemEventMesh()
marketplace_store = InMemoryMarketplace()
memory_repo = InMemoryMemoryRepository()
fix_knowledge_service = FixKnowledgeService(
    control_plane_dir=ROOT_PATH / ".eaos",
    repo_root=ROOT_PATH,
)
enterprise_knowledge_graph = EnterpriseKnowledgeGraphBuilder(
    root_dir=ROOT_PATH,
    graph_repo=knowledge_graph_adapter,
    policy_bundle=policy_bundle_service,
    fix_knowledge=fix_knowledge_service,
    capabilities_provider=lambda: [
        c.model_dump(mode="json") for c in list_capability_contracts()
    ],
)
knowledge_graph_adapter.bind_graph_builder(enterprise_knowledge_graph)
agent_registry = InMemoryAgentRegistry()
intelligence_registry = InMemoryIntelligenceRegistry()
civilization_repo = InMemoryCivilizationRegistry()

db_url = os.getenv("DATABASE_URL", "postgresql://eaos:eaos@localhost:5432/eaos")

try:
    postgres_knowledge_repo = PostgresKnowledgeRepository(db_url)
    knowledge_repo = SplayCacheKnowledgeRepository(postgres_knowledge_repo)
    identity_repo: Any = PostgresUserRepository(db_url)
    evolution_repo: Any = PostgresEvolutionRepository(db_url)
    autonomous_repo: Any = PostgresAutonomousRepository(db_url)
except Exception:
    knowledge_repo = SplayCacheKnowledgeRepository(None)
    identity_repo = InMemoryUserRepository()
    evolution_repo = InMemoryEvolutionRepository()
    autonomous_repo = InMemoryAutonomousRepository()

evo_council = EvolutionGovernanceCouncil()
reflection_repo = InMemoryReflectionRepository()
learning_repo = InMemoryExperienceRepository()
prediction_repo = InMemoryPredictionRepository()
simulation_repo = InMemorySimulationRepository()

capability_registry = InMemoryCapabilityRegistry()
capability_registry.register(
    BusinessCapability(capability_type="cap-01", name="Knowledge Management")
)
capability_registry.register(
    BusinessCapability(capability_type="cap-02", name="Identity Management")
)

spec_registry = InMemorySpecificationRegistry()
workflow_registry = InMemoryWorkflowRegistry()
telemetry_service = TelemetryService()
idempotency_service = IdempotencyService()
event_bus = EventBus()
federation_repo = federation_registry

prometheus_exporter = telemetry_service


class TopologyUseCase:
    """Live Topology Audit Use Case combining SystemIntegrationAuditor and Knowledge Graph."""

    def get_audit_report(self) -> dict[str, Any]:
        topo = integration_auditor.audit_topological_connectivity()
        health = enterprise_knowledge_graph.get_health()
        connectivity_pct = (
            (topo.active_directories_count / topo.total_root_directories) * 100.0
            if topo.total_root_directories > 0
            else 0.0
        )
        return {
            "status": "ACTIVE" if health["status"] == "ok" else "DEGRADED",
            "connectivity": f"{connectivity_pct:.1f}%",
            "connected_directories": topo.active_directories_count,
            "total_directories": topo.total_root_directories,
            "isolated_directories": topo.isolated_directories_count,
            "all_connected": topo.all_connected,
            "knowledge_nodes": health["node_count"],
            "knowledge_relationships": health["relationship_count"],
            "graph_sha256": health["graph_sha256"],
        }


topology_use_case = TopologyUseCase()

notification_container = NotificationContainer()
billing_container = BillingContainer()
analytics_container = AnalyticsContainer()
identity_container = create_identity_container(repository=identity_repo)
