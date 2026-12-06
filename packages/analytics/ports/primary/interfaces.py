from typing import Protocol

from ..domain.models import AnalyticsData


class AnalyticsService(Protocol):
    def get_analytics(self, id: int) -> AnalyticsData: ...
