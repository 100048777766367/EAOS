"""Analytics Domain Models."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class MetricEvent:
    """Metric Event Domain Entity."""

    metric_name: str
    value: float
    dimensions: dict[str, Any] = field(default_factory=dict)
    id: str = field(default_factory=lambda: f"evt_{uuid.uuid4().hex[:12]}")
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class AnalyticsData:
    """Analytics Data Transfer Model."""

    id: int | str
    metric_name: str = "default_metric"
    data: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class MetricTrendPoint:
    """Single observed metric value at a point in time."""

    value: float
    timestamp: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class AnalyticsMetricEntity:
    """Aggregated system health metric entity with trend history."""

    system_id: str
    trends: list[MetricTrendPoint] = field(default_factory=list)
    metric_id: str = field(default_factory=lambda: f"met_{uuid.uuid4().hex[:12]}")
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class BusinessHealthReport:
    """Computed business health and ROI report."""

    traffic: int
    customers: int
    revenue: float
    cost: float
    conversion_rate: float
    net_profit: float
    roi_percentage: float
