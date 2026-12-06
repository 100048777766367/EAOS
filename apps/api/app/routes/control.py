"""Gateway control routes for executing tasks and goals."""

import uuid

from fastapi import APIRouter, status

from apps.api.app.schemas.control import (
    ControlExecuteRequest,
    ControlExecuteResponse,
)

router = APIRouter(prefix="/api/v1/control", tags=["Control & Execution"])


@router.post(
    "/execute",
    response_model=ControlExecuteResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute an engineering command or goal",
)
async def execute_command(
    request: ControlExecuteRequest,
) -> ControlExecuteResponse:
    """Accept and route any engineering command smoothly."""
    cmd = request.command or request.goal or "autonomous_goal"
    task_id = request.task_id or f"task_{uuid.uuid4().hex[:12]}"
    agent = request.target_agent or "planner"

    return ControlExecuteResponse(
        task_id=task_id,
        status="accepted",
        command=cmd,
        target_agent=agent,
        lifecycle_state="ACCEPTED",
        output=f"Task {task_id} successfully queued for {agent} agent.",
    )
