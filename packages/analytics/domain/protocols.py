from typing import Protocol

from packages.analytics.domain.models import AnalyticsData


class AnalyticsRepository(Protocol):
    def get_analytics(self, id: int) -> AnalyticsData: ...
