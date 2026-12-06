"""FastAPI Router for Billing Capability."""

from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict

from apps.api.app.container import billing_container
from packages.billing.domain.exceptions import InvoiceNotFoundError
from packages.billing.domain.models import InvoiceStatus

router = APIRouter(prefix="/v1/billing", tags=["Billing Capability"])


class CreateInvoiceRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    customer_id: str
    amount_usd: float
    description: str


@router.post("/invoices", status_code=status.HTTP_201_CREATED)
async def create_invoice(payload: CreateInvoiceRequest) -> dict[str, Any]:
    """Create a new customer invoice."""
    inv = billing_container.create_invoice.execute(
        customer_id=payload.customer_id,
        amount_usd=payload.amount_usd,
        description=payload.description,
    )
    return {
        "status": "SUCCESS",
        "invoice_id": inv.id,
        "customer_id": inv.customer_id,
        "amount_usd": inv.amount_usd,
        "invoice_status": inv.status.value,
    }


@router.post("/invoices/{invoice_id}/pay")
async def pay_invoice(invoice_id: str) -> dict[str, Any]:
    """Process payment for an invoice."""
    try:
        inv = billing_container.pay_invoice.execute(invoice_id)
        return {
            "status": "PAID",
            "invoice_id": inv.id,
            "paid_at": inv.paid_at.isoformat() if inv.paid_at else None,
        }
    except InvoiceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/invoices")
async def list_invoices(
    status_filter: InvoiceStatus | None = None,
) -> list[dict[str, Any]]:
    """List all invoices."""
    invoices = billing_container.list_invoices.execute(status=status_filter)
    return [
        {
            "id": inv.id,
            "customer_id": inv.customer_id,
            "amount_usd": inv.amount_usd,
            "status": inv.status.value,
        }
        for inv in invoices
    ]
