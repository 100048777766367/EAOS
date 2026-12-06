"""Analytics Application Use Cases."""

from __future__ import annotations

from typing import Any

from packages.analytics.domain.models import (
    AnalyticsMetricEntity,
    BusinessHealthReport,
    MetricEvent,
    MetricTrendPoint,
)
from packages.analytics.ports.repository import AnalyticsRepository


class TrackMetricUseCase:
    def __init__(self, repository: AnalyticsRepository) -> None:
        self._repository = repository

    def execute(
        self,
        metric_name: str,
        value: float,
        dimensions: dict[str, Any] | None = None,
    ) -> MetricEvent:
        event = MetricEvent(
            metric_name=metric_name,
            value=value,
            dimensions=dimensions or {},
        )
        return self._repository.record(event)


class AggregateMetricsUseCase:
    def __init__(self, repository: AnalyticsRepository) -> None:
        self._repository = repository

    def execute(self, metric_name: str) -> dict[str, Any]:
        events = self._repository.list_by_name(metric_name)
        if not events:
            return {"metric_name": metric_name, "count": 0, "avg": 0.0, "total": 0.0}
        total = sum(e.value for e in events)
        return {
            "metric_name": metric_name,
            "count": len(events),
            "total": total,
            "avg": total / len(events),
        }


class ComputeSystemHealthUseCase:
    """Computes an AnalyticsMetricEntity snapshot for a target system."""

    def execute(self, system_id: str, metric_value: float) -> AnalyticsMetricEntity:
        return AnalyticsMetricEntity(
            system_id=system_id,
            trends=[MetricTrendPoint(value=metric_value)],
        )


class CalculateBusinessHealthUseCase:
    """Calculates conversion rate, net profit, and ROI percentage."""

    def execute(
        self,
        traffic: int,
        customers: int,
        revenue: float,
        cost: float,
    ) -> BusinessHealthReport:
        conversion_rate = (customers / traffic * 100.0) if traffic > 0 else 0.0
        net_profit = revenue - cost
        roi_percentage = round((net_profit / cost * 100.0), 2) if cost > 0 else 0.0
        return BusinessHealthReport(
            traffic=traffic,
            customers=customers,
            revenue=revenue,
            cost=cost,
            conversion_rate=conversion_rate,
            net_profit=net_profit,
            roi_percentage=roi_percentage,
        )
