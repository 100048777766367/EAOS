"""Billing Domain Exceptions."""

from __future__ import annotations


class BillingDomainError(Exception):
    """Base exception for billing domain."""


class InvoiceNotFoundError(BillingDomainError):
    """Raised when invoice is not found."""


class PaymentProcessingError(BillingDomainError):
    """Raised when payment fails."""
