from typing import Protocol

from ..domain.models import AnalyticsData


class AnalyticsController(Protocol):
    def get_analytics(self, id: int) -> AnalyticsData: ...
