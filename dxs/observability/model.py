from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Observation:
    name: str
    timestamp: datetime
    value: float
    unit: str = ""
    execution_id: str | None = None
    phase: str | None = None
    status: str | None = None


__all__ = ["Observation"]
