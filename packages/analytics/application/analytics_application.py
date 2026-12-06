from packages.analytics.adapters.analytics_adapter import AnalyticsAdapter
from packages.analytics.domain.analytics_domain import AnalyticsRepository
from packages.analytics.domain.models import AnalyticsData
from packages.analytics.ports.analytics_port import AnalyticsPort


class AnalyticsApplication:
    """Ứng dụng phân tích"""

    def __init__(self, repository: AnalyticsRepository):
        self.port = AnalyticsPort(repository)
        self.adapter = AnalyticsAdapter(self.port)

    def get_analytics(self, id: int) -> AnalyticsData:
        return self.adapter.get_analytics(id)

    def save_analytics(self, analytics: AnalyticsData) -> None:
        self.adapter.save_analytics(analytics)
