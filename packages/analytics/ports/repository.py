"""Analytics Repository Port."""

from __future__ import annotations

from typing import Protocol

from packages.analytics.domain.models import MetricEvent


class AnalyticsRepository(Protocol):
    def record(self, event: MetricEvent) -> MetricEvent: ...
    def list_by_name(self, metric_name: str) -> list[MetricEvent]: ...
    def list_all(self) -> list[MetricEvent]: ...
