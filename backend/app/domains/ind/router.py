"""API router for Indents, Allocations, and Dry-Out Alerts (IND)."""
from datetime import date
from decimal import Decimal
from typing import Annotated, List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.database import tenant_session
from app.core.dependencies import TupleSessionContext, require_permission
from app.domains.ind.models import IndentStatus
from app.domains.ind.schemas import (
    IndentCreate, IndentResponse, IndentTransitionRequest,
    AllocationQuotaCreate, AllocationQuotaResponse,
    DryOutAlertCheckRequest, DryOutAlertResponse,
)
from app.domains.ind.services import IndentService, IndentError

router = APIRouter(prefix="/indents", tags=["Indents & Allocation"])
_svc = IndentService()


def _err(e: IndentError):
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.get("", response_model=List[IndentResponse])
async def list_indents(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:read"))],
    status_filter: Optional[IndentStatus] = Query(None, alias="status"),
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.list_indents(session, ctx.tenant_id, status_filter)


@router.get("/{indent_id}", response_model=IndentResponse)
async def get_indent(
    indent_id: uuid.UUID,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:read"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        indent = await _svc.get_indent(session, ctx.tenant_id, indent_id)
        if not indent:
            raise HTTPException(status_code=404, detail=f"Indent {indent_id} not found")
        return indent


@router.post("", response_model=IndentResponse, status_code=201)
async def create_indent(
    body: IndentCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.create_indent(
                session=session,
                tenant_id=ctx.tenant_id,
                source_node_id=body.source_node_id,
                destination_node_id=body.destination_node_id,
                requested_delivery_date=body.requested_delivery_date,
                partner_id=body.partner_id,
                items_data=[item.model_dump() for item in body.items],
                created_by=ctx.user_id,
            )
        except IndentError as e:
            _err(e)


@router.post("/{indent_id}/transition", response_model=IndentResponse)
async def transition_indent(
    indent_id: uuid.UUID,
    body: IndentTransitionRequest,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.transition_indent(
                session=session,
                tenant_id=ctx.tenant_id,
                indent_id=indent_id,
                target_status=body.target_status,
                cancellation_reason=body.cancellation_reason,
            )
        except IndentError as e:
            _err(e)


@router.post("/quotas", response_model=AllocationQuotaResponse, status_code=201)
async def allocate_quota(
    body: AllocationQuotaCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.allocate_quota(
            session=session,
            tenant_id=ctx.tenant_id,
            node_id=body.node_id,
            product_id=body.product_id,
            quantity_litres=body.quantity_litres,
            period_month=body.period_month,
            period_year=body.period_year,
        )


@router.post("/dry-out-alerts/check", response_model=Optional[DryOutAlertResponse])
async def check_dry_out(
    body: DryOutAlertCheckRequest,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.check_dry_out(
            session=session,
            tenant_id=ctx.tenant_id,
            node_id=body.node_id,
            tank_id=body.tank_id,
            product_id=body.product_id,
            current_stock_litres=body.current_stock_litres,
            daily_run_rate_litres=body.daily_run_rate_litres,
        )
