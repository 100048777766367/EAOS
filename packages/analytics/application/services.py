from ..domain.models import AnalyticsData
from ..domain.protocols import AnalyticsRepository
from ..ports.primary.interfaces import AnalyticsService


class AnalyticsServiceImpl(AnalyticsService):
    def __init__(self, repository: AnalyticsRepository):
        self.repository = repository

    def get_analytics(self, id: int) -> AnalyticsData:
        return self.repository.get_analytics(id)
