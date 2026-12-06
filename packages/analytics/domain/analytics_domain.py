from dataclasses import dataclass
from typing import Protocol


@dataclass
class AnalyticsData:
    """Dữ liệu phân tích"""

    id: int
    name: str
    value: float


class AnalyticsRepository(Protocol):
    """Giao diện repository cho phân tích"""

    def get_analytics(self, id: int) -> AnalyticsData: ...

    def save_analytics(self, analytics: AnalyticsData) -> None: ...
