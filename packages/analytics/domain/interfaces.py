# Định nghĩa các interface trong domain
from .entities import AnalyticEntity


class AnalyticRepository:
    def get_analytic(self, id: int) -> AnalyticEntity:
        # Interface để lấy dữ liệu phân tích
        pass

    def create_analytic(self, name: str, data: dict) -> AnalyticEntity:
        # Interface để tạo mới dữ liệu phân tích
        pass
