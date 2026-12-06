"""Memory and Hybrid Search Router."""

from typing import Annotated, Any, cast

from fastapi import APIRouter, Body
from pydantic import BaseModel, ConfigDict, Field

from apps.api.app.container import (
    ROOT_PATH,
    fix_knowledge_service,
    idempotency_service,
    knowledge_graph_adapter,
    memory_repo,
)
from kernel.governance.constitution_amendment import (
    AmendmentDeliberationReport,
    AmendmentProposal,
    ConstitutionalAmendmentCouncil,
)
from packages.memory.application.dto import MemoryResponse, StoreMemoryCommand
from packages.memory.application.handlers import StoreMemoryHandler
from packages.memory.domain.entities import MemoryRecord
from packages.memory.domain.fix_knowledge import (
    ChangeStrategy,
    EvolutionReviewResult,
    FixHistoryQuery,
    FixKnowledgeGraph,
    FixLifecycleEvent,
    FixRecord,
    RetrievalContext,
    RetrievalTrigger,
    StrategyRecommendation,
)
from packages.memory.infrastructure.hybrid_graph_vector import HybridSearchResult

router = APIRouter(tags=["Memory & Search"])


class FixConsultRequest(BaseModel):
    """On-demand consultation payload for Fix & Failure Memory."""

    model_config = ConfigDict(frozen=True)

    component: str = ""
    failure_type: str = ""
    root_cause: str = ""
    error_signature: str = ""
    file_path: str = ""
    free_text: str = ""
    proposed_strategy: ChangeStrategy = ChangeStrategy.PATCH
    triggers: list[RetrievalTrigger] = Field(default_factory=list)
    is_routine_chat: bool = False
    has_new_evidence: bool = False
    new_evidence_summary: str = ""
    limit: int = Field(default=5, ge=1, le=50)


@router.get("/v1/memory", response_model=list[MemoryRecord])
async def v1_list_memories() -> list[MemoryRecord]:
    return memory_repo.list_all()


@router.post("/v1/memory/store", response_model=MemoryResponse, status_code=201)
async def v1_store_memory(body: dict[str, Any]) -> MemoryResponse:
    req_data = body.get("request", body)
    idem_key = body.get("idempotency_key")

    cmd = StoreMemoryCommand(
        decision_id=req_data.get("decision_id", "PR-01"),
        outcome=req_data.get("outcome", "SUCCESS"),
        evidence_summary=req_data.get("evidence_summary", ""),
        lesson_learned=req_data.get("lesson_learned", ""),
        key_learnings=req_data.get("key_learnings", []),
    )
    handler = StoreMemoryHandler(memory_repo)
    if idem_key:
        return cast(
            MemoryResponse,
            idempotency_service.process(idem_key, handler.handle, cmd),
        )
    return handler.handle(cmd)


@router.post("/memory/hybrid-search")
async def hybrid_memory_search(
    request: dict[str, Any] | None = None,
    query: Annotated[str | None, Body(embed=True)] = None,
) -> list[HybridSearchResult]:
    search_query = query
    if not search_query and isinstance(request, dict):
        search_query = str(request.get("query", ""))
    if not search_query:
        search_query = "Architecture Rules"

    return knowledge_graph_adapter.hybrid_search(query=search_query)


@router.get("/v1/memory/fixes", response_model=list[FixRecord])
async def list_fix_records() -> list[FixRecord]:
    """List persisted FixRecord entries from `.eaos/fixes/`."""
    return fix_knowledge_service.repository.list_fixes()


@router.post("/v1/memory/fixes/consult", response_model=StrategyRecommendation)
async def consult_fix_history(req: FixConsultRequest) -> StrategyRecommendation:
    """On-demand Fix & Failure Memory consultation with Do-Not-Repeat advisory."""
    return fix_knowledge_service.consult_history(
        FixHistoryQuery(
            component=req.component,
            failure_type=req.failure_type,
            root_cause=req.root_cause,
            error_signature=req.error_signature,
            file_path=req.file_path,
            free_text=req.free_text,
            limit=req.limit,
        ),
        RetrievalContext(
            triggers=tuple(req.triggers),
            is_routine_chat=req.is_routine_chat,
            has_new_evidence=req.has_new_evidence,
            new_evidence_summary=req.new_evidence_summary,
        ),
        proposed_strategy=req.proposed_strategy,
    )


@router.get("/v1/memory/fixes/graph", response_model=FixKnowledgeGraph)
async def get_fix_knowledge_graph(
    component: str | None = None,
    root_cause: str | None = None,
) -> FixKnowledgeGraph:
    """Return Fix Knowledge Graph linking Failure -> RootCause -> Component -> Fix -> Strategy -> Evidence -> Lesson."""
    return fix_knowledge_service.build_fix_knowledge_graph(
        component=component,
        root_cause_query=root_cause,
    )


@router.get("/v1/memory/fixes/events", response_model=list[FixLifecycleEvent])
async def list_fix_lifecycle_events(task_id: str | None = None) -> list[FixLifecycleEvent]:
    """Return append-only hash-chained fix lifecycle events from `.eaos/events/`."""
    return fix_knowledge_service.repository.list_events(task_id=task_id)


@router.post("/v1/memory/fixes/review/{task_id}", response_model=EvolutionReviewResult)
async def review_task_evolution(task_id: str) -> EvolutionReviewResult:
    """Post-task governed self-evolution review (never mutates Constitution/Governance)."""
    return fix_knowledge_service.review_task_for_evolution(task_id)


@router.post(
    "/v1/memory/fixes/review/{task_id}/deliberate",
    response_model=AmendmentDeliberationReport,
)
async def deliberate_task_evolution_with_council(
    task_id: str,
) -> AmendmentDeliberationReport:
    """Submit task evolution lessons directly to EAOS 5-Board BFT Council (ADR-0011)."""
    review = fix_knowledge_service.review_task_for_evolution(task_id)
    lesson_summaries = "; ".join(
        f"{lesson.lesson_id} ({lesson.category.value}): {lesson.summary}"
        for lesson in review.proposed_lessons[:5]
    ) or f"Task {task_id} completed with {review.successful_fixes} successful fix(es)."
    proposal = AmendmentProposal(
        amendment_id=f"EVO-{task_id[:16].upper()}",
        target_rule=(
            "L6 Architecture/Governance Evolution"
            if (review.requires_adr or review.requires_human_approval)
            else "Continuous Engineering Evolution"
        ),
        proposed_text=f"Adopt verified repair lessons for {task_id}: {lesson_summaries}",
        reasoning=(
            f"Autonomous evolution review across {review.failures_reviewed} failure(s), "
            f"{review.successful_fixes} succeeded fix(es), {review.failed_fixes} failed fix(es)."
        ),
    )
    council = ConstitutionalAmendmentCouncil(root_dir=ROOT_PATH)
    return council.deliberate(proposal)
