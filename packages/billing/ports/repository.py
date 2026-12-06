"""Billing Repository Port (Interface)."""

from __future__ import annotations

from typing import Protocol

from packages.billing.domain.models import Invoice, InvoiceStatus


class BillingRepository(Protocol):
    def save(self, invoice: Invoice) -> Invoice: ...
    def get_by_id(self, invoice_id: str) -> Invoice | None: ...
    def list_all(self, status: InvoiceStatus | None = None) -> list[Invoice]: ...
