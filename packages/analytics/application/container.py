"""Analytics Dependency Injection Container."""

from __future__ import annotations

from packages.analytics.adapters.in_memory_repo import (
    InMemoryAnalyticsRepository,
)
from packages.analytics.application.use_cases import (
    AggregateMetricsUseCase,
    TrackMetricUseCase,
)
from packages.analytics.ports.repository import AnalyticsRepository


class AnalyticsContainer:
    def __init__(self, repository: AnalyticsRepository | None = None) -> None:
        self.repository = repository or InMemoryAnalyticsRepository()
        self.track_metric = TrackMetricUseCase(self.repository)
        self.aggregate_metrics = AggregateMetricsUseCase(self.repository)
