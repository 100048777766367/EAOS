"""Live Enterprise Knowledge Graph & Artifact API Router (ADR-0015)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from apps.api.app.container import (
    enterprise_knowledge_graph,
    knowledge_graph_adapter,
    knowledge_repo,
)
from packages.knowledge.application.use_cases import (
    StoreKnowledgeRequest,
    StoreKnowledgeUseCase,
)
from packages.knowledge.domain.models import KnowledgeArtifact
from packages.knowledge_graph.application.dto import (
    GraphResponse,
    IngestGraphBatchCommand,
)
from packages.knowledge_graph.application.use_cases import IngestKnowledgeGraphUseCase
from packages.knowledge_graph.infrastructure.enterprise_graph_builder import (
    VALID_KNOWLEDGE_CATEGORIES,
)

router = APIRouter(tags=["Knowledge"])


@router.post("/knowledge", response_model=KnowledgeArtifact, status_code=201)
async def create_knowledge(request: StoreKnowledgeRequest) -> KnowledgeArtifact:
    """Store a KnowledgeArtifact and immediately index it for Hybrid RRF retrieval."""
    use_case = StoreKnowledgeUseCase(knowledge_repo)
    artifact = use_case.execute(request)
    knowledge_graph_adapter.index_artifact(
        item_id=f"ART:{artifact.id}",
        content=f"{artifact.title} {artifact.content}",
        source_type="knowledge_artifact",
        neighbors=("CONSTITUTION-V3",),
    )
    return artifact


@router.get("/api/v1/knowledge/topology")
@router.get("/v1/knowledge/topology")
async def get_knowledge_topology() -> dict[str, Any]:
    """Return live Enterprise Knowledge Graph topology across ADRs, Policies, Services & Domains."""
    return enterprise_knowledge_graph.get_topology_payload("GLOBAL-GRAPH")


@router.get("/api/v1/knowledge/graph/{graph_id}")
@router.get("/v1/knowledge/graph/{graph_id}")
async def get_knowledge_graph(graph_id: str) -> dict[str, Any]:
    """Return live Enterprise Knowledge Graph view for the requested `graph_id`."""
    return enterprise_knowledge_graph.get_topology_payload(graph_id)


@router.post("/api/v1/knowledge/graph/sync")
@router.post("/v1/knowledge/graph/sync")
async def sync_knowledge_graph() -> dict[str, Any]:
    """Force fresh resynchronization of the Enterprise Knowledge Graph & Hybrid RRF index."""
    enterprise_knowledge_graph.sync("GLOBAL-GRAPH")
    knowledge_graph_adapter.refresh_hybrid_index()
    health = enterprise_knowledge_graph.get_health()
    return {
        **health,
        "health_status": health["status"],
        "status": "SYNCED",
    }


@router.post("/api/v1/knowledge/graph/ingest", response_model=GraphResponse, status_code=201)
@router.post("/v1/knowledge/graph/ingest", response_model=GraphResponse, status_code=201)
async def ingest_knowledge_graph_batch(
    command: IngestGraphBatchCommand,
) -> GraphResponse:
    """Ingest custom semantic nodes and edges into the live Knowledge Graph and Hybrid index."""
    use_case = IngestKnowledgeGraphUseCase(knowledge_graph_adapter)
    response = use_case.execute(command)
    enterprise_knowledge_graph.sync(command.graph_id)
    knowledge_graph_adapter.refresh_hybrid_index()
    return response


@router.get("/api/v1/knowledge/nodes/{category}")
@router.get("/v1/knowledge/nodes/{category}")
async def get_nodes_by_category(category: str) -> list[dict[str, Any]]:
    """Return real Knowledge Graph nodes filtered by canonical EAOS category."""
    cat_upper = category.upper()
    if cat_upper not in VALID_KNOWLEDGE_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid node category: {category}",
        )
    return enterprise_knowledge_graph.get_nodes_by_category(cat_upper)


@router.get("/api/v1/knowledge/lineage/{node_id}")
@router.get("/v1/knowledge/lineage/{node_id}")
async def get_node_lineage(node_id: str, depth: int = 1) -> dict[str, Any]:
    """Compute live multi-hop upstream and downstream BFS lineage for a graph node."""
    return enterprise_knowledge_graph.get_lineage(node_id=node_id, depth=depth)


@router.get("/api/v1/knowledge/health")
@router.get("/v1/knowledge/health")
async def get_knowledge_health() -> dict[str, Any]:
    """Return empirical Knowledge Graph health metrics across live EAOS sources."""
    return enterprise_knowledge_graph.get_health()
