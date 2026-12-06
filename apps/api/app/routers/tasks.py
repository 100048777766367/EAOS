"""Gateway Task Lifecycle Router implementing Pillars 1 through 5."""

from __future__ import annotations

import asyncio
from contextlib import suppress
from typing import Any

from fastapi import (
    APIRouter,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
)
from pydantic import BaseModel, ConfigDict, Field

from apps.api.app.task_lifecycle.control_plane import task_control_plane
from apps.api.app.task_lifecycle.merkle_vault import merkle_vault_service
from apps.api.app.task_lifecycle.models import (
    ControlDirectiveRequest,
    TaskStatusDTO,
)
from apps.api.app.task_lifecycle.self_healing_engine import (
    self_healing_engine,
)
from apps.api.app.task_lifecycle.self_healing_models import (
    MerkleProofVaultDTO,
    SelfHealingConvergenceDTO,
)
from apps.api.app.task_lifecycle.service import task_lifecycle_service
from apps.api.app.task_lifecycle.swarm_models import SwarmDagExecutionDTO
from apps.api.app.task_lifecycle.swarm_orchestrator import swarm_orchestrator

router = APIRouter(tags=["Task Lifecycle"])


class CommandExecutionRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    command: str = Field(min_length=1, max_length=1_000_000)
    target_agent: str = Field(default="planner")
    priority: str = Field(default="Medium")
    context: dict[str, Any] = Field(default_factory=dict)


class AuthorizationDecisionBody(BaseModel):
    """Backward-compatible authorization/rejection payload for AIDE."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    decision: str | None = None
    reason: str | None = None
    directive: str | None = None


class CommandExecutionResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: str
    task_id: str
    lifecycle_state: str
    output: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


@router.post("/api/v1/control/execute", response_model=CommandExecutionResponse)
async def execute_command(
    payload: CommandExecutionRequest,
) -> CommandExecutionResponse:
    """Submit a governed task and initiate WAL-backed lifecycle."""
    status = await task_lifecycle_service.submit(
        command=payload.command.strip(),
        target_agent=payload.target_agent,
    )
    return CommandExecutionResponse(
        status=status.lifecycle_state.value,
        task_id=status.task_id,
        lifecycle_state=status.lifecycle_state.value,
        output=status.output,
        metadata={
            "target": status.target_agent,
            "governance": status.governance,
            "verification": status.verification,
            "evidence": status.evidence,
            "error": status.error,
            "correlation_id": status.correlation_id,
        },
    )


@router.get("/api/v1/tasks", response_model=list[TaskStatusDTO])
async def list_tasks() -> list[TaskStatusDTO]:
    """Return all active and completed tasks."""
    records = task_lifecycle_service.list_all()
    return [task_lifecycle_service.to_status(r) for r in records]


@router.get("/api/v1/tasks/{task_id}", response_model=TaskStatusDTO)
async def get_task_status(task_id: str) -> TaskStatusDTO:
    """Return current status snapshot for a Gateway task."""
    status = task_lifecycle_service.get(task_id)
    if status is None:
        raise HTTPException(status_code=404, detail="task not found")
    return status


@router.get("/api/v1/tasks/{task_id}/diffs")
async def get_task_diffs(task_id: str) -> list[dict[str, Any]]:
    """Return real file diffs from self-healing cycles for a Gateway task."""
    status = task_lifecycle_service.get(task_id)
    if status is None:
        raise HTTPException(status_code=404, detail="task not found")
    report = self_healing_engine._reports.get(task_id)
    if report is None:
        return []
    return [
        {
            "file": cycle.affected_file,
            "status": "MODIFIED",
            "cycle": cycle.cycle,
            "verified": cycle.verification_passed,
            "patch": cycle.suggested_patch_diff,
        }
        for cycle in report.cycles
        if cycle.affected_file
    ]


@router.get("/api/v1/tasks/{task_id}/verification")
async def get_task_verification(task_id: str) -> dict[str, Any]:
    """Return real verification report for a Gateway task."""
    status = task_lifecycle_service.get(task_id)
    if status is None:
        raise HTTPException(status_code=404, detail="task not found")
    if isinstance(status.verification, dict):
        passed = bool(status.verification.get("passed", False))
        return {
            "status": "PASSED" if passed else "FAILED",
            **status.verification,
        }
    return {"status": "PENDING", "passed": False}


@router.post("/api/v1/tasks/{task_id}/authorize")
async def authorize_task(
    task_id: str,
    body: AuthorizationDecisionBody | None = None,
) -> dict[str, Any]:
    """Authorize/resume a paused Gateway task via TaskControlPlane (ADR-0009)."""
    record = task_lifecycle_service.get_raw_record(task_id)
    if record is None:
        raise HTTPException(status_code=404, detail="task not found")
    res = await task_control_plane.resume_task(record)
    return {
        **res,
        "lifecycle_status": res.get("status"),
        "status": "AUTHORIZED",
        "taskId": task_id,
        "reason": body.reason if body else None,
    }


@router.post("/api/v1/tasks/{task_id}/reject")
async def reject_task(
    task_id: str,
    body: AuthorizationDecisionBody | None = None,
) -> dict[str, Any]:
    """Reject/abort a Gateway task with rollback via TaskControlPlane (ADR-0009)."""
    record = task_lifecycle_service.get_raw_record(task_id)
    if record is None:
        raise HTTPException(status_code=404, detail="task not found")
    res = await task_control_plane.abort_task(record, rollback=True)
    return {
        **res,
        "lifecycle_status": res.get("status"),
        "status": "DENIED",
        "taskId": task_id,
        "reason": body.reason if body else None,
    }


@router.post("/api/v1/control/pause/{task_id}", response_model=TaskStatusDTO)
async def pause_task_direct(
    task_id: str,
    body: AuthorizationDecisionBody | None = None,
) -> TaskStatusDTO:
    """Pause a running Gateway task (AIDE RealEaosAdapter compatibility)."""
    record = task_lifecycle_service.get_raw_record(task_id)
    if record is None:
        raise HTTPException(status_code=404, detail="task not found")
    await task_control_plane.pause_task(
        record, (body.reason if body and body.reason else "Operator pause")
    )
    return task_lifecycle_service.to_status(record)


@router.post("/api/v1/control/resume/{task_id}", response_model=TaskStatusDTO)
async def resume_task_direct(task_id: str) -> TaskStatusDTO:
    """Resume a paused Gateway task (AIDE RealEaosAdapter compatibility)."""
    record = task_lifecycle_service.get_raw_record(task_id)
    if record is None:
        raise HTTPException(status_code=404, detail="task not found")
    await task_control_plane.resume_task(record)
    return task_lifecycle_service.to_status(record)


@router.post("/api/v1/control/intervene/{task_id}", response_model=TaskStatusDTO)
async def intervene_task_direct(
    task_id: str,
    body: AuthorizationDecisionBody,
) -> TaskStatusDTO:
    """Inject operator directive into a Gateway task."""
    record = task_lifecycle_service.get_raw_record(task_id)
    if record is None:
        raise HTTPException(status_code=404, detail="task not found")
    await task_control_plane.intervene_task(record, body.directive or "")
    return task_lifecycle_service.to_status(record)


@router.post("/api/v1/control/abort/{task_id}", response_model=TaskStatusDTO)
async def abort_task_direct(task_id: str) -> TaskStatusDTO:
    """Abort a Gateway task with rollback."""
    record = task_lifecycle_service.get_raw_record(task_id)
    if record is None:
        raise HTTPException(status_code=404, detail="task not found")
    await task_control_plane.abort_task(record, rollback=True)
    return task_lifecycle_service.to_status(record)


@router.get(
    "/api/v1/swarm/dag/{task_id}", response_model=SwarmDagExecutionDTO
)
@router.get(
    "/api/v1/tasks/{task_id}/dag", response_model=SwarmDagExecutionDTO
)
async def get_task_swarm_dag(task_id: str) -> SwarmDagExecutionDTO:
    """Return Swarm DAG Execution topology for active task."""
    dag = swarm_orchestrator.get_dag(task_id)
    if dag is None:
        dag = swarm_orchestrator.build_standard_dag(
            task_id, f"Goal for {task_id}"
        )
    return dag


@router.get(
    "/api/v1/self-healing/{task_id}", response_model=SelfHealingConvergenceDTO
)
async def get_self_healing_report(task_id: str) -> SelfHealingConvergenceDTO:
    """Return bounded 3-cycle SWE self-healing convergence diagnostics."""
    return self_healing_engine.get_or_create_report(task_id)


@router.post(
    "/api/v1/self-healing/advance/{task_id}",
    response_model=SelfHealingConvergenceDTO,
)
async def advance_self_healing_cycle(
    task_id: str,
) -> SelfHealingConvergenceDTO:
    """Advance one bounded SWE self-healing cycle."""
    return await self_healing_engine.advance_cycle(task_id)


@router.get(
    "/api/v1/evidence/merkle-vault/{task_id}",
    response_model=MerkleProofVaultDTO,
)
async def get_merkle_proof_vault(task_id: str) -> MerkleProofVaultDTO:
    """Return Quantum-resistant SHA3-256 Merkle Proof Vault."""
    return merkle_vault_service.get_or_create_vault(task_id)


@router.post(
    "/api/v1/evidence/seal-merkle/{task_id}",
    response_model=MerkleProofVaultDTO,
)
async def seal_merkle_evidence(task_id: str) -> MerkleProofVaultDTO:
    """Persist and seal Merkle Proof Vault with PQC authority signoff."""
    return await merkle_vault_service.seal_and_persist_vault(task_id)


@router.get("/api/v1/architecture/audit-52-layers/{task_id}")
async def audit_52_layers(task_id: str) -> dict[str, Any]:
    """Execute 52 Canonical Layer Boundary compliance audit."""
    return merkle_vault_service.audit_canonical_52_layers(task_id)


@router.post("/api/v1/tasks/{task_id}/control")
async def dispatch_task_control(
    task_id: str,
    directive: ControlDirectiveRequest,
) -> dict[str, Any]:
    """Execute bidirectional control directive (pause, resume, abort)."""
    record = task_lifecycle_service.get_raw_record(task_id)
    if record is None:
        raise HTTPException(status_code=404, detail="task not found")

    action = directive.action.lower()
    if action in {"task.pause", "pause"}:
        return await task_control_plane.pause_task(
            record, directive.reason or "Operator pause"
        )
    if action in {"task.resume", "resume"}:
        return await task_control_plane.resume_task(record)
    if action in {"task.intervene", "intervene"}:
        return await task_control_plane.intervene_task(
            record, directive.directive or ""
        )
    if action in {"task.abort", "abort"}:
        return await task_control_plane.abort_task(
            record, rollback=directive.rollback
        )

    raise HTTPException(status_code=400, detail=f"Unsupported action: {action}")


@router.websocket("/api/v1/tasks/events")
async def all_tasks_events(websocket: WebSocket) -> None:
    """Global WebSocket feed streaming all task events across the system."""
    await websocket.accept()
    sent_count = 0
    try:
        while True:
            all_evs = task_lifecycle_service.all_events()
            for ev in all_evs[sent_count:]:
                await websocket.send_json(ev.model_dump(mode="json"))
            sent_count = len(all_evs)
            await task_lifecycle_service.wait_for_global_event_count(sent_count)
    except (WebSocketDisconnect, asyncio.CancelledError):
        return


@router.websocket("/api/v1/tasks/{task_id}/events")
async def task_events(websocket: WebSocket, task_id: str) -> None:
    """Duplex WebSocket for specific task event stream and live control."""
    await websocket.accept()
    record = task_lifecycle_service.get_raw_record(task_id)
    if record is None:
        await websocket.send_json({"error": {"message": "task not found"}})
        await websocket.close(code=1008)
        return

    sent_count = 0

    async def sender() -> None:
        nonlocal sent_count
        while True:
            events = task_lifecycle_service.events_for(task_id)
            for event in events[sent_count:]:
                await websocket.send_json(event.model_dump(mode="json"))
            sent_count = len(events)
            cur = task_lifecycle_service.get(task_id)
            if cur and cur.lifecycle_state.value in {
                "completed",
                "failed",
                "denied",
                "cancelled",
            }:
                break
            await task_lifecycle_service.wait_for_event_count(
                task_id, sent_count
            )

    async def receiver() -> None:
        while True:
            data = await websocket.receive_json()
            act = data.get("action", "").lower()
            if act in {"task.pause", "pause"}:
                res = await task_control_plane.pause_task(
                    record, data.get("reason", "WS pause")
                )
                await websocket.send_json({"event_type": "task.paused", **res})
            elif act in {"task.resume", "resume"}:
                res = await task_control_plane.resume_task(record)
                await websocket.send_json(
                    {"event_type": "task.resumed", **res}
                )
            elif act in {"task.intervene", "intervene"}:
                res = await task_control_plane.intervene_task(
                    record, data.get("directive", "")
                )
                await websocket.send_json(
                    {"event_type": "task.intervened", **res}
                )
            elif act in {"task.abort", "abort"}:
                res = await task_control_plane.abort_task(
                    record, rollback=data.get("rollback", True)
                )
                await websocket.send_json(
                    {"event_type": "task.aborted", **res}
                )

    sender_task = asyncio.create_task(sender())
    receiver_task = asyncio.create_task(receiver())
    try:
        done, pending = await asyncio.wait(
            {sender_task, receiver_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
            with suppress(asyncio.CancelledError, WebSocketDisconnect, Exception):
                await task
        if sender_task in done:
            with suppress(Exception):
                await websocket.close(code=1000)
    except (WebSocketDisconnect, asyncio.CancelledError):
        for task in (sender_task, receiver_task):
            if not task.done():
                task.cancel()
                with suppress(asyncio.CancelledError, Exception):
                    await task
        return
