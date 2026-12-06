# Định nghĩa các usecase trong domain
from .entities import AnalyticEntity


class AnalyticUsecase:
    def get_analytic(self, id: int) -> AnalyticEntity:
        # Logic để lấy dữ liệu phân tích
        pass

    def create_analytic(self, name: str, data: dict) -> AnalyticEntity:
        # Logic để tạo mới dữ liệu phân tích
        pass
