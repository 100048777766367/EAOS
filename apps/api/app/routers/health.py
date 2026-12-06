"""Health, Readiness, and System Status Router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Response, status
from fastapi.responses import HTMLResponse, JSONResponse

from apps.api.app.container import ROOT_PATH, telemetry_service
from apps.api.app.dto.api_response_dto import HealthResponse
from apps.api.app.task_lifecycle.swe_engine import verify_dxs_architecture
from packages.knowledge.infrastructure.vault_factory import (
    create_knowledge_vault_adapter,
)
from tools.dashboard.control_room import ControlRoomDashboard

router = APIRouter(tags=["Health & Status"])


@router.get("/favicon.ico", include_in_schema=False)
async def favicon_api() -> Response:
    """Handle browser favicon request cleanly without 404."""
    return Response(status_code=204)


@router.get("/")
async def root_system_status() -> dict[str, Any]:
    """Root status probe providing system overview."""
    return {
        "system": "Enterprise Architecture Operating System (EAOS)",
        "status": "READY",
        "version": "0.1.0",
        "governance": "ARCHITECTURE_CONSTITUTION.md v3.0",
        "control_room_dashboard": "/dashboard",
        "api_documentation": "/docs",
        "health_check": "/health",
        "readiness_check": "/ready",
        "metrics_endpoint": "/metrics",
    }


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Live liveness probe reflecting actual DXS & Constitutional status."""
    constitution_ok = (ROOT_PATH / "ARCHITECTURE_CONSTITUTION.md").is_file()
    dxs_ok, _ = verify_dxs_architecture()
    score = 100 if (constitution_ok and dxs_ok) else (50 if constitution_ok else 0)
    return HealthResponse(
        status="healthy" if score == 100 else "degraded",
        version="0.1.0",
        governance="ARCHITECTURE_CONSTITUTION.md v3.0",
        doctor_score=score,
    )


@router.get("/ready")
async def readiness() -> JSONResponse:
    """Production readiness probe checking Constitution, DXS AST, and Knowledge Vault."""
    constitution_ok = (ROOT_PATH / "ARCHITECTURE_CONSTITUTION.md").is_file()
    dxs_ok, dxs_msg = verify_dxs_architecture()
    vault_status = create_knowledge_vault_adapter().get_status()
    ready = bool(constitution_ok and dxs_ok and vault_status.available)
    payload: dict[str, Any] = {
        "ready": ready,
        "status": "ready" if ready else "not_ready",
        "checks": {
            "constitution_present": constitution_ok,
            "dxs_architecture": {"passed": dxs_ok, "detail": dxs_msg},
            "knowledge_vault": {
                "available": vault_status.available,
                "mode": vault_status.mode,
                "notes": vault_status.total_notes,
                "adrs": vault_status.total_adrs,
            },
        },
        "telemetry": telemetry_service.snapshot(),
    }
    return JSONResponse(
        status_code=status.HTTP_200_OK if ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload,
    )


@router.get("/dashboard", response_class=HTMLResponse)
@router.get("/agent-control", response_class=HTMLResponse)
async def get_dashboard() -> HTMLResponse:
    dashboard = ControlRoomDashboard(ROOT_PATH)
    return HTMLResponse(content=dashboard.render_html())
