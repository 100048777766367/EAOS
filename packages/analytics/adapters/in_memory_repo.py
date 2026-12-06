"""In-Memory Analytics Repository Adapter."""

from __future__ import annotations

from packages.analytics.domain.models import MetricEvent


class InMemoryAnalyticsRepository:
    def __init__(self) -> None:
        self._events: list[MetricEvent] = []

    def record(self, event: MetricEvent) -> MetricEvent:
        self._events.append(event)
        return event

    def list_by_name(self, metric_name: str) -> list[MetricEvent]:
        return [e for e in self._events if e.metric_name == metric_name]

    def list_all(self) -> list[MetricEvent]:
        return list(self._events)
