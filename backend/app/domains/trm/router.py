"""FastAPI router for Terminal Management (TRM) domain.

Endpoints mounted at /api/v1/terminal/*:
  Tanks          — TRM-01
  Receipts       — TRM-02
  Gantry orders  — TRM-03
  Weighbridge    — TRM-04
  Stock ledger   — TRM-05/06
  Permits        — TRM-09
"""

from __future__ import annotations

import uuid
from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.database import tenant_session
from app.core.dependencies import TupleSessionContext, require_permission
from app.domains.trm import services
from app.domains.trm.schemas import (
    GantryAuthoriseRequest, GantryLoadRequest, GantryOrderCreate, GantryOrderResponse,
    LedgerAdjustmentCreate, PermitCreate, PermitResponse,
    StockLedgerResponse, TerminalReceiptCreate, TerminalReceiptResponse,
    TerminalTankCreate, TerminalTankResponse, WeighbridgeCreate, WeighbridgeResponse,
)

router = APIRouter(prefix="/terminal", tags=["Terminal Management"])


def _err(e: services.TerminalError) -> None:
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


# ── Tanks ─────────────────────────────────────────────────────────────────────

@router.get("/tanks", response_model=List[TerminalTankResponse])
async def list_tanks(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:view"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.list_tanks(session, ctx.tenant_id)


@router.post("/tanks", response_model=TerminalTankResponse, status_code=201)
async def create_tank(
    body: TerminalTankCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.create_tank(session, ctx.tenant_id, body)


# ── Receipts ──────────────────────────────────────────────────────────────────

@router.get("/receipts", response_model=List[TerminalReceiptResponse])
async def list_receipts(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:view"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.list_receipts(session, ctx.tenant_id)


@router.post("/receipts", response_model=TerminalReceiptResponse, status_code=201)
async def create_receipt(
    body: TerminalReceiptCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await services.create_receipt(session, ctx.tenant_id, body)
        except services.TerminalError as e:
            _err(e)


# ── Gantry Loading Orders ─────────────────────────────────────────────────────

@router.get("/gantry", response_model=List[GantryOrderResponse])
async def list_loading_orders(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:view"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.list_loading_orders(session, ctx.tenant_id)


@router.post("/gantry", response_model=GantryOrderResponse, status_code=201)
async def create_loading_order(
    body: GantryOrderCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await services.create_loading_order(session, ctx.tenant_id, body)
        except services.TerminalError as e:
            _err(e)


@router.post("/gantry/{order_id}/authorise", response_model=GantryOrderResponse)
async def authorise_loading(
    order_id: uuid.UUID,
    body: GantryAuthoriseRequest,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await services.authorise_loading(session, ctx.tenant_id, order_id, ctx.user_id, body)
        except services.TerminalError as e:
            _err(e)


@router.post("/gantry/{order_id}/load", response_model=GantryOrderResponse)
async def record_loading(
    order_id: uuid.UUID,
    body: GantryLoadRequest,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await services.record_loading(session, ctx.tenant_id, order_id, ctx.user_id, body)
        except services.TerminalError as e:
            _err(e)


# ── Weighbridge ───────────────────────────────────────────────────────────────

@router.post("/weighbridge", response_model=WeighbridgeResponse, status_code=201)
async def create_weighbridge_record(
    body: WeighbridgeCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.create_weighbridge_record(session, ctx.tenant_id, body)


# ── Stock Ledger ──────────────────────────────────────────────────────────────

@router.get("/ledger/{tank_id}", response_model=List[StockLedgerResponse])
async def get_ledger(
    tank_id: uuid.UUID,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:view"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.list_ledger(session, ctx.tenant_id, tank_id)


@router.post("/ledger/adjustment", response_model=StockLedgerResponse, status_code=201)
async def post_adjustment(
    body: LedgerAdjustmentCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await services.post_adjustment(session, ctx.tenant_id, ctx.user_id, body)
        except services.TerminalError as e:
            _err(e)


# ── Permits to Work ───────────────────────────────────────────────────────────

@router.get("/permits", response_model=List[PermitResponse])
async def list_permits(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:view"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.list_permits(session, ctx.tenant_id)


@router.post("/permits", response_model=PermitResponse, status_code=201)
async def create_permit(
    body: PermitCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.create_permit(session, ctx.tenant_id, ctx.user_id, body)


@router.post("/permits/{permit_id}/close", response_model=PermitResponse)
async def close_permit(
    permit_id: uuid.UUID,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("terminal:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await services.close_permit(session, ctx.tenant_id, permit_id)
        except services.TerminalError as e:
            _err(e)
