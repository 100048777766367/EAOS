# ADR-0015: Executable Knowledge Architecture — Live Enterprise Knowledge Graph & Hybrid RRF Search

## Metadata
- **ID:** ADR-0015
- **Status:** Accepted (Ratified by EAOS Constitutional Amendment Council — 5/5 BFT Synod)
- **Council Audit TX:** `TX-AMEND-DD8918E8` · **Evolution TX:** `TX-EVO-D01BB910`
- **Scope:** `packages/knowledge_graph/infrastructure/enterprise_graph_builder.py`, `packages/memory/infrastructure/hybrid_graph_vector.py`, `apps/api/app/container.py`, `apps/api/app/routers/knowledge.py`, `apps/api/app/capability_contracts.py`
- **Related:** `ADR-0005`, `ADR-0010`, `ADR-0012`, `ADR-0014`, `ROADMAP.md` (Knowledge Architecture)

## Context
System audit of the Knowledge Architecture pillar (`ROADMAP.md` maturity: 55%) exposed three major hardcoded stubs:
1. All five Knowledge Graph endpoints in `apps/api/app/routers/knowledge.py` (`/v1/knowledge/{topology,graph/{id},nodes/{cat},lineage/{id},health}`) returned static placeholder dicts (`KNOW-001`, empty `relationships`, hardcoded `node_count: 42`) disconnected from live ADRs, policies, services, capabilities, and Fix Memory.
2. `packages/memory/infrastructure/hybrid_graph_vector.py` (`HybridGraphVectorRetriever.hybrid_search`) ignored both `query` and `top_k` and always returned a single static `HybridSearchResult(item_id="doc_101")`.
3. `TopologyUseCase` in `apps/api/app/container.py` returned a hardcoded `{"status": "ACTIVE", "connectivity": "100%"}` stub.

## Decision
1. **Live Enterprise Knowledge Graph Builder:** Implement `EnterpriseKnowledgeGraphBuilder` in `packages/knowledge_graph/infrastructure/enterprise_graph_builder.py` (strictly respecting `packages -> ["kernel"]` boundaries with capabilities injected via provider) to project live semantic nodes and relationships across `ARCHITECTURE_CONSTITUTION.md`, active ADRs (`docs/adr/*.md`), all 7 Policy-as-Code domains (`policies/`), live Runtime Control Plane services (`.eaos/runtime/service-registry.json`), monorepo domain packages (`packages/*`), Gateway capabilities, `.eaos/` Fix Memory records, and dynamically ingested nodes, with real multi-hop BFS lineage traversal and empirical health scoring.
2. **Real Reciprocal Rank Fusion (RRF) Hybrid Retriever:** Replace the hardcoded stub in `packages/memory/infrastructure/hybrid_graph_vector.py` with a deterministic zero-network TF-IDF Cosine Vector + 1-hop Knowledge Graph Neighbor Boost retriever fused via authentic RRF (`k=60`).
3. **Gateway & Contract Integration:** Wire live `enterprise_knowledge_graph` into `apps/api/app/routers/knowledge.py` (including `/v1/knowledge/graph/sync` and `/v1/knowledge/graph/ingest`), upgrade `TopologyUseCase` in `apps/api/app/container.py`, and register `knowledge.graph` in `apps/api/app/capability_contracts.py`.

## Verification
- Verified by `tests/test_sprint5_knowledge_graph_hybrid_search.py`, `tests/contract/test_knowledge_api.py`, full Sprint 1–4 regression suites, `ruff check`, `mypy --follow-imports=silent`, and `.eaos/runtime/` re-materialization.
