"""Analytics Port Interface Definition."""

from __future__ import annotations

from typing import Protocol

from packages.analytics.domain.models import AnalyticsData


class AnalyticsPort(Protocol):
    def get_analytics(self, id: int) -> AnalyticsData: ...
    def save_analytics(self, analytics: AnalyticsData) -> None: ...
