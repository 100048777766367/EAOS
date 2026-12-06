"""Billing Application Use Cases."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

from packages.billing.domain.exceptions import InvoiceNotFoundError
from packages.billing.domain.models import Invoice, InvoiceStatus
from packages.billing.ports.repository import BillingRepository


class CreateInvoiceUseCase:
    def __init__(self, repository: BillingRepository) -> None:
        self._repository = repository

    def execute(self, customer_id: str, amount_usd: float, description: str) -> Invoice:
        invoice = Invoice(
            customer_id=customer_id,
            amount_usd=amount_usd,
            description=description,
        )
        return self._repository.save(invoice)


class PayInvoiceUseCase:
    def __init__(self, repository: BillingRepository) -> None:
        self._repository = repository

    def execute(self, invoice_id: str) -> Invoice:
        invoice = self._repository.get_by_id(invoice_id)
        if invoice is None:
            raise InvoiceNotFoundError(f"Invoice {invoice_id} not found.")
        paid = replace(invoice, status=InvoiceStatus.PAID, paid_at=datetime.now(UTC))
        return self._repository.save(paid)


class ListInvoicesUseCase:
    def __init__(self, repository: BillingRepository) -> None:
        self._repository = repository

    def execute(self, status: InvoiceStatus | None = None) -> list[Invoice]:
        return self._repository.list_all(status=status)
