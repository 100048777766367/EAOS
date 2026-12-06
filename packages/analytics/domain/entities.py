# Định nghĩa các entity trong domain
from dataclasses import dataclass


@dataclass
class AnalyticEntity:
    id: int
    name: str
    data: dict
