"""Billing Dependency Injection Container."""

from __future__ import annotations

from packages.billing.adapters.in_memory_repo import InMemoryBillingRepository
from packages.billing.application.use_cases import (
    CreateInvoiceUseCase,
    ListInvoicesUseCase,
    PayInvoiceUseCase,
)
from packages.billing.ports.repository import BillingRepository


class BillingContainer:
    def __init__(self, repository: BillingRepository | None = None) -> None:
        self.repository = repository or InMemoryBillingRepository()
        self.create_invoice = CreateInvoiceUseCase(self.repository)
        self.pay_invoice = PayInvoiceUseCase(self.repository)
        self.list_invoices = ListInvoicesUseCase(self.repository)
