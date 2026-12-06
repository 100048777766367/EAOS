"""Billing Domain Models and Value Objects."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class InvoiceStatus(StrEnum):
    PENDING = "pending"
    PAID = "paid"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class Invoice:
    """Invoice Domain Entity."""

    customer_id: str
    amount_usd: float
    description: str
    id: str = field(default_factory=lambda: f"inv_{uuid.uuid4().hex[:12]}")
    status: InvoiceStatus = InvoiceStatus.PENDING
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    paid_at: datetime | None = None
