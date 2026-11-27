"""API router for Commercial Finance, Party Ledger and Invoicing (FIN)."""
from datetime import date
from decimal import Decimal
from typing import Annotated, List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.database import tenant_session
from app.core.dependencies import TupleSessionContext, require_permission
from app.domains.fin.models import PartyEntryType, InvoiceStatus
from app.domains.fin.schemas import (
    PartyLedgerEntryCreate, PartyLedgerEntryResponse,
    CommercialInvoiceGenerateRequest, CommercialInvoiceResponse,
    CommercialPaymentCreate, CommercialPaymentResponse,
)
from app.domains.fin.services import FinanceService, FinanceError

router = APIRouter(prefix="/commercial", tags=["Commercial Finance & Settlement"])
_svc = FinanceService()


def _err(e: FinanceError):
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.get("/ledger/{partner_id}", response_model=List[PartyLedgerEntryResponse])
async def get_party_ledger(
    partner_id: uuid.UUID,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:read"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.get_party_ledger(session, ctx.tenant_id, partner_id)


@router.get("/balance/{partner_id}", response_model=dict)
async def get_running_balance(
    partner_id: uuid.UUID,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:read"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        balance = await _svc.get_running_balance(session, ctx.tenant_id, partner_id)
        return {"partner_id": str(partner_id), "running_balance": balance}


@router.get("/invoices", response_model=List[CommercialInvoiceResponse])
async def list_invoices(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:read"))],
    partner_id: Optional[uuid.UUID] = Query(None),
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.list_invoices(session, ctx.tenant_id, partner_id)


@router.post("/invoices/generate", response_model=CommercialInvoiceResponse, status_code=201)
async def generate_invoice(
    body: CommercialInvoiceGenerateRequest,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.generate_invoice_from_indent(
                session=session,
                tenant_id=ctx.tenant_id,
                indent_id=body.indent_id,
                partner_id=body.partner_id,
                credit_days=body.credit_days,
            )
        except FinanceError as e:
            _err(e)


@router.post("/payments", response_model=CommercialPaymentResponse, status_code=201)
async def record_payment(
    body: CommercialPaymentCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.record_payment(
                session=session,
                tenant_id=ctx.tenant_id,
                partner_id=body.partner_id,
                payment_method=body.payment_method,
                amount=body.amount,
                reference_number=body.reference_number or f"REF-{uuid.uuid4().hex[:6].upper()}",
                invoice_id=body.invoice_id,
            )
        except FinanceError as e:
            _err(e)
