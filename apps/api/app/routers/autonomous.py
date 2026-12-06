"""Autonomous Loop and Self-Rewrite Router."""

from typing import Annotated, Any, cast

from fastapi import APIRouter, Body, HTTPException

from apps.api.app.container import (
    autonomous_repo,
    civilization_repo,
    evo_council,
    evolution_repo,
    federation_repo,
    fix_knowledge_service,
    intelligence_registry,
    knowledge_repo,
    learning_repo,
    memory_repo,
    prediction_repo,
    reflection_repo,
    self_rewrite_repo,
    simulation_repo,
    workflow_registry,
)
from apps.api.app.dto.api_response_dto import WasmExecuteRequest
from apps.api.app.task_lifecycle.swe_engine import verify_dxs_architecture
from engine.sandbox.wasm_runtime import SandboxExecutionResult
from packages.autonomous.application.use_cases import (
    LoopCycleRequest,
    RunAutonomousLoopUseCase,
)
from packages.autonomous.domain.models import LoopCycle
from packages.evolution.domain.models import EvolutionObject, Provenance
from packages.learning.domain.models import Experience, Lesson
from packages.reflection.application.use_cases import AnalyzeReflectionUseCase
from packages.reflection.domain.models import ReflectionReport
from packages.self_rewrite.application.dto import SelfRewriteRequest
from packages.self_rewrite.application.use_cases import RunSelfRewriteUseCase
from packages.self_rewrite.domain.models import SelfRewriteJob

router = APIRouter(tags=["Autonomous & Self-Rewrite"])


@router.post("/reflection/analyze", response_model=ReflectionReport, status_code=201)
async def analyze_reflection_report(
    subject_id: Annotated[str, Body(embed=True)],
    trigger_event: Annotated[str, Body(embed=True)],
    passed_checks: Annotated[bool, Body(embed=True)],
) -> ReflectionReport:
    use_case = AnalyzeReflectionUseCase(reflection_repo)
    return use_case.execute(
        subject_id=subject_id, trigger_event=trigger_event, passed_checks=passed_checks
    )


@router.post("/evolution/propose", status_code=201)
async def propose_evolution(
    request: dict[str, Any] | None = None,
    obj_id: Annotated[str | None, Body(embed=True)] = None,
    name: Annotated[str | None, Body(embed=True)] = None,
) -> dict[str, Any]:
    target_id = obj_id
    target_name = name
    payload_data: dict[str, Any] = {}
    if isinstance(request, dict):
        if not target_id:
            target_id = str(request.get("obj_id", "EVO-001"))
        if not target_name:
            target_name = str(request.get("name", "Evolution Proposal"))
        raw_payload = request.get("payload")
        if isinstance(raw_payload, dict):
            payload_data = raw_payload

    final_id = target_id or "EVO-001"
    evo_obj = EvolutionObject(
        id=final_id,
        name=target_name or f"Evolution {final_id}",
        payload=payload_data,
        provenance=Provenance(author="api_gateway", triggered_by="evolution.propose"),
    )
    saved = evolution_repo.save(evo_obj)
    return {
        "status": "PROPOSED",
        "obj_id": saved.id,
        "proposal_id": saved.id,
        "name": saved.name,
        "version": saved.version.to_string(),
    }


@router.post("/evolution/evaluate-fitness/{evolution_id}")
async def evaluate_evolution_fitness(evolution_id: str) -> dict[str, Any]:
    existing = evolution_repo.find_by_id(evolution_id)
    dxs_ok, dxs_msg = verify_dxs_architecture()
    if not dxs_ok:
        score = 0.0
    elif existing is not None:
        score = 100.0
    else:
        score = 75.0
    return {
        "evolution_id": evolution_id,
        "found_in_repository": existing is not None,
        "passed": dxs_ok,
        "fitness_score": score,
        "dxs_evidence": dxs_msg,
    }


@router.post("/learning/ingest", status_code=201)
async def ingest_learning_experience(
    request: dict[str, Any] | None = None,
) -> dict[str, Any]:
    exp_id = "EXP-001"
    title = "Operational Experience"
    reflection_id = "REF-001"
    takeaway = "Observed execution outcome."
    action_item = "Record in learning repository."
    if isinstance(request, dict):
        exp_id = str(request.get("experience_id", exp_id))
        title = str(request.get("title", title))
        reflection_id = str(request.get("reflection_id", reflection_id))
        takeaway = str(request.get("takeaway", takeaway))
        action_item = str(request.get("action_item", action_item))

    exp = Experience(
        id=exp_id,
        reflection_id=reflection_id,
        title=title,
        lessons=[
            Lesson(
                id=f"LES-{exp_id}",
                takeaway=takeaway,
                action_item=action_item,
            )
        ],
    )
    saved = learning_repo.save(exp)
    return {
        "status": "INGESTED",
        "experience_id": saved.id,
        "stored_total": len(learning_repo.list_all()),
    }


@router.post("/self-rewrite/run", response_model=SelfRewriteJob, status_code=201)
async def run_self_rewrite_engine(request: SelfRewriteRequest) -> SelfRewriteJob:
    use_case = RunSelfRewriteUseCase(self_rewrite_repo)
    return use_case.execute(request)


@router.post("/sandbox/wasm/execute")
async def execute_wasm_sandbox(
    request: WasmExecuteRequest | dict[str, Any],
) -> SandboxExecutionResult:
    code = str(request.get("patch_code", "")) if isinstance(request, dict) else request.patch_code
    return cast(
        SandboxExecutionResult,
        self_rewrite_repo.execute_isolated_patch(patch_code=code),
    )


@router.post("/autonomous/run-cycle", response_model=LoopCycle, status_code=201)
async def run_autonomous_loop_cycle(request: LoopCycleRequest) -> LoopCycle:
    services = {
        "knowledge_repo": knowledge_repo,
        "memory_repo": memory_repo,
        "intelligence_registry": intelligence_registry,
        "workflow_registry": workflow_registry,
        "reflection_repo": reflection_repo,
        "learning_repo": learning_repo,
        "prediction_repo": prediction_repo,
        "simulation_repo": simulation_repo,
        "self_rewrite_repo": self_rewrite_repo,
        "evolution_repo": evolution_repo,
        "evo_council": evo_council,
        "fix_knowledge_service": fix_knowledge_service,
        "federation_registry": federation_repo if "federation_repo" in locals() else None,
        "civilization_repo": civilization_repo,
    }
    use_case = RunAutonomousLoopUseCase(autonomous_repo, services)
    try:
        return use_case.execute(request)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
