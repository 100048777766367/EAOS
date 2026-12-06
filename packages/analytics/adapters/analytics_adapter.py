from packages.analytics.domain.analytics_domain import AnalyticsData
from packages.analytics.ports.analytics_port import AnalyticsPort


class AnalyticsAdapter:
    """Bộ điều hợp cho phân tích"""

    def __init__(self, port: AnalyticsPort):
        self.port = port

    def get_analytics(self, id: int) -> AnalyticsData:
        return self.port.get_analytics(id)

    def save_analytics(self, analytics: AnalyticsData) -> None:
        self.port.save_analytics(analytics)
