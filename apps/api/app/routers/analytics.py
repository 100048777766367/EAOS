"""FastAPI Router for Analytics Capability."""

from typing import Any

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict

from apps.api.app.container import analytics_container

router = APIRouter(prefix="/v1/analytics", tags=["Analytics Capability"])


class TrackMetricRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    metric_name: str
    value: float
    dimensions: dict[str, Any] = {}


@router.post("/events", status_code=status.HTTP_201_CREATED)
async def track_event(payload: TrackMetricRequest) -> dict[str, Any]:
    """Track a telemetry/business metric event."""
    evt = analytics_container.track_metric.execute(
        metric_name=payload.metric_name,
        value=payload.value,
        dimensions=payload.dimensions,
    )
    return {
        "status": "TRACKED",
        "event_id": evt.id,
        "metric_name": evt.metric_name,
        "value": evt.value,
        "timestamp": evt.timestamp.isoformat(),
    }


@router.get("/metrics/{metric_name}")
async def get_aggregated_metric(metric_name: str) -> dict[str, Any]:
    """Retrieve aggregated metrics summary."""
    return analytics_container.aggregate_metrics.execute(metric_name)
