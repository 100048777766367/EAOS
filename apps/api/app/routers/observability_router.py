"""Live Prometheus & Observability Metrics Router for EAOS."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from apps.api.app.container import telemetry_service
from apps.api.app.task_lifecycle.swe_engine import verify_dxs_architecture
from packages.knowledge.infrastructure.vault_factory import (
    create_knowledge_vault_adapter,
)

router = APIRouter(tags=["Observability"])


@router.get("/metrics", response_class=PlainTextResponse)
async def get_prometheus_metrics() -> str:
    """Expose live Prometheus OpenMetrics text from TelemetryService, DXS & Vault."""
    dxs_ok, _ = verify_dxs_architecture()
    vault_status = create_knowledge_vault_adapter().get_status()
    return telemetry_service.generate_prometheus_metrics_text(
        dxs_healthy=dxs_ok,
        vault_notes=vault_status.total_notes,
        vault_adrs=vault_status.total_adrs,
    )
