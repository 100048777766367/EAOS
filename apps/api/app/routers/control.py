"""Gateway control routes executing real governance, vault, and DXS checks."""

from __future__ import annotations

import hashlib
import time
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, WebSocket, status

from apps.api.app.container import policy_evaluator
from apps.api.app.schemas.control import (
    ControlExecuteRequest,
    ControlExecuteResponse,
)
from apps.api.app.task_lifecycle.swe_engine import verify_dxs_architecture
from packages.knowledge.infrastructure.vault_factory import (
    create_knowledge_vault_adapter,
)

router = APIRouter(prefix="/api/v1/control", tags=["Control & Execution"])

_CONTROL_REGO_POLICY = """package eaos.control.execute
input.has_command == "true"
"""


class TaskLifecycleHub:
    """Manages WebSocket connections and real task lifecycle snapshots."""

    def __init__(self) -> None:
        self.active_connections: list[WebSocket] = []
        self.tasks: dict[str, dict[str, Any]] = {}

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, event: dict[str, Any]) -> None:
        for connection in list(self.active_connections):
            try:
                await connection.send_json(event)
            except Exception:
                self.disconnect(connection)


task_hub = TaskLifecycleHub()


async def execute_task_lifecycle_loop(
    task_id: str, command: str, target_agent: str
) -> None:
    """Execute real live governance, Knowledge Vault, and DXS verification loop."""
    # 1. ACCEPTED
    task_hub.tasks[task_id] = {
        "task_id": task_id,
        "status": "ACCEPTED",
        "command": command,
        "agent": target_agent,
        "progress": 15,
    }
    await task_hub.broadcast(
        {
            "type": "LIFECYCLE_EVENT",
            "task_id": task_id,
            "state": "ACCEPTED",
            "progress": 15,
            "message": f"Task {task_id} accepted for {target_agent}.",
        }
    )

    # 2. PLANNING — live Knowledge Vault inspection
    vault_health = create_knowledge_vault_adapter().get_status()
    task_hub.tasks[task_id]["status"] = "PLANNING"
    task_hub.tasks[task_id]["progress"] = 40
    thought = (
        f"1. Analyzing command: '{command}'\n"
        f"2. Knowledge Vault ({vault_health.mode}): "
        f"{vault_health.total_notes} notes, {vault_health.total_adrs} ADRs\n"
        f"3. Enforcing OPA/Rego and DXS architecture gates."
    )
    await task_hub.broadcast(
        {
            "type": "LIFECYCLE_EVENT",
            "task_id": task_id,
            "state": "PLANNING",
            "progress": 40,
            "thought": thought,
            "message": "Loaded live Knowledge Vault context and governance policy.",
        }
    )

    # 3. AUTHORIZATION — real OPA/Rego policy check
    policy_ok, policy_results = policy_evaluator.compile_and_eval(
        rego_script=_CONTROL_REGO_POLICY,
        input_payload={"has_command": "true" if command.strip() else "false"},
    )
    if not policy_ok:
        violations = [r.message for r in policy_results if not r.passed]
        task_hub.tasks[task_id]["status"] = "DENIED"
        task_hub.tasks[task_id]["progress"] = 100
        task_hub.tasks[task_id]["result"] = f"Policy Denied: {violations}"
        await task_hub.broadcast(
            {
                "type": "LIFECYCLE_EVENT",
                "task_id": task_id,
                "state": "DENIED",
                "progress": 100,
                "message": f"OPA Policy Denied: {violations}",
            }
        )
        return

    # 4. VERIFYING — real DXS Architecture Checker
    task_hub.tasks[task_id]["status"] = "VERIFYING"
    task_hub.tasks[task_id]["progress"] = 85
    dxs_ok, dxs_msg = verify_dxs_architecture()
    await task_hub.broadcast(
        {
            "type": "LIFECYCLE_EVENT",
            "task_id": task_id,
            "state": "VERIFYING",
            "progress": 85,
            "message": f"DXS Architecture check: {dxs_msg}",
        }
    )

    # 5. COMPLETED or FAILED + SHA-256 Evidence Sealing
    final_state = "COMPLETED" if dxs_ok else "FAILED"
    evidence_payload = f"{task_id}:{command}:{final_state}:{dxs_msg}:{time.time()}"
    evidence_hash = hashlib.sha256(evidence_payload.encode("utf-8")).hexdigest()

    result_text = (
        f"Task {task_id} -> {final_state}\n"
        f"- Command: {command}\n"
        f"- Agent: {target_agent}\n"
        f"- Knowledge Vault: {vault_health.mode} "
        f"({vault_health.total_notes} notes, {vault_health.total_adrs} ADRs)\n"
        f"- DXS Verification: {dxs_msg}\n"
        f"- SHA-256 Evidence: {evidence_hash[:16]}..."
    )

    task_hub.tasks[task_id]["status"] = final_state
    task_hub.tasks[task_id]["progress"] = 100
    task_hub.tasks[task_id]["evidence_hash"] = evidence_hash
    task_hub.tasks[task_id]["result"] = result_text

    await task_hub.broadcast(
        {
            "type": "LIFECYCLE_EVENT",
            "task_id": task_id,
            "state": final_state,
            "progress": 100,
            "evidence_hash": evidence_hash,
            "content": result_text,
            "message": result_text,
        }
    )


@router.post(
    "/execute",
    response_model=ControlExecuteResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute an engineering command or goal with live lifecycle",
)
async def execute_command(
    request: ControlExecuteRequest,
    background_tasks: BackgroundTasks,
) -> ControlExecuteResponse:
    """Accept, route, and run background autonomous lifecycle."""
    cmd = request.command or request.goal or "autonomous_goal"
    task_id = request.task_id or f"task_{uuid.uuid4().hex[:12]}"
    agent = request.target_agent or "planner"

    background_tasks.add_task(
        execute_task_lifecycle_loop,
        task_id=task_id,
        command=cmd,
        target_agent=agent,
    )

    return ControlExecuteResponse(
        task_id=task_id,
        status="accepted",
        command=cmd,
        target_agent=agent,
        lifecycle_state="ACCEPTED",
        output=f"Task {task_id} successfully queued and active in autonomous lifecycle.",
    )


@router.get("/tasks/{task_id}")
async def get_task_lifecycle(task_id: str) -> dict[str, Any]:
    """Return real recorded lifecycle state for task_id."""
    return task_hub.tasks.get(
        task_id,
        {
            "task_id": task_id,
            "status": "NOT_FOUND",
            "progress": 0,
            "message": f"Task '{task_id}' has not been scheduled yet.",
        },
    )
