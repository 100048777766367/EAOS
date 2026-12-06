"""In-Memory Billing Repository Adapter."""

from __future__ import annotations

from packages.billing.domain.models import Invoice, InvoiceStatus


class InMemoryBillingRepository:
    def __init__(self) -> None:
        self._storage: dict[str, Invoice] = {}

    def save(self, invoice: Invoice) -> Invoice:
        self._storage[invoice.id] = invoice
        return invoice

    def get_by_id(self, invoice_id: str) -> Invoice | None:
        return self._storage.get(invoice_id)

    def list_all(self, status: InvoiceStatus | None = None) -> list[Invoice]:
        invoices = list(self._storage.values())
        if status is None:
            return invoices
        return [inv for inv in invoices if inv.status == status]
