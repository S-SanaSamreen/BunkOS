"""API router for Refinery & Trade domain (Phase 5).

Endpoints mounted at /api/v1/refinery/*:
  Crude Cargoes  — CRD §5.2
  Refinery Runs  — REF §5.3
  Product Batches — REF §5.3 / TRC §5.13
  Trade Deals    — TRD §5.4
  Customs Entries — TRD §5.4
  Batch Genealogy — TRC §5.13
"""

from __future__ import annotations

import uuid
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.database import tenant_session
from app.core.dependencies import TupleSessionContext, require_permission
from app.domains.ref.models import CargoStatus, CustomsStatus, QualityStatus
from app.domains.ref.schemas import (
    BatchGenealogyLinkCreate,
    BatchGenealogyLinkResponse,
    BatchHoldRequest,
    BatchQualityDecision,
    CrudeCargoCreate,
    CrudeCargoResponse,
    CrudeCargoStatusUpdate,
    CustomsEntryCreate,
    CustomsEntryResponse,
    CustomsStatusUpdate,
    ProductBatchCreate,
    ProductBatchResponse,
    RefineryRunComplete,
    RefineryRunCreate,
    RefineryRunResponse,
    TradeDealCreate,
    TradeDealResponse,
)
from app.domains.ref.services import RefineryTradeError, RefineryTradeService

router = APIRouter(prefix="/refinery", tags=["Refinery & Trade"])
_svc = RefineryTradeService()


def _err(e: RefineryTradeError) -> None:
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


# ── Crude Cargoes ─────────────────────────────────────────────────────────────

@router.get("/cargoes", response_model=List[CrudeCargoResponse])
async def list_cargoes(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:view"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.list_cargoes(session, ctx.tenant_id)


@router.post("/cargoes", response_model=CrudeCargoResponse, status_code=201)
async def create_cargo(
    body: CrudeCargoCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.create_cargo(session, ctx.tenant_id, **body.model_dump())


@router.patch("/cargoes/{cargo_id}/status", response_model=CrudeCargoResponse)
async def update_cargo_status(
    cargo_id: uuid.UUID,
    body: CrudeCargoStatusUpdate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.update_cargo_status(
                session, ctx.tenant_id, cargo_id,
                status=body.status,
                shore_received_mt=body.shore_received_mt,
                discharge_date=body.discharge_date,
            )
        except RefineryTradeError as e:
            _err(e)


# ── Refinery Runs ─────────────────────────────────────────────────────────────

@router.get("/runs", response_model=List[RefineryRunResponse])
async def list_runs(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:view"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.list_runs(session, ctx.tenant_id)


@router.post("/runs", response_model=RefineryRunResponse, status_code=201)
async def create_run(
    body: RefineryRunCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.create_run(session, ctx.tenant_id, **body.model_dump())


@router.post("/runs/{run_id}/complete", response_model=RefineryRunResponse)
async def complete_run(
    run_id: uuid.UUID,
    body: RefineryRunComplete,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.complete_run(session, ctx.tenant_id, run_id, **body.model_dump())
        except RefineryTradeError as e:
            _err(e)


# ── Product Batches ───────────────────────────────────────────────────────────

@router.get("/batches", response_model=List[ProductBatchResponse])
async def list_batches(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:view"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.list_batches(session, ctx.tenant_id)


@router.post("/batches", response_model=ProductBatchResponse, status_code=201)
async def create_batch(
    body: ProductBatchCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.create_batch(session, ctx.tenant_id, **body.model_dump())


@router.patch("/batches/{batch_id}/quality", response_model=ProductBatchResponse)
async def record_quality_decision(
    batch_id: uuid.UUID,
    body: BatchQualityDecision,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.record_quality_decision(
                session, ctx.tenant_id, batch_id,
                quality_status=body.quality_status,
                released_by=ctx.user_id,
                lab_result_summary=body.lab_result_summary,
                hold_reason=body.hold_reason,
            )
        except RefineryTradeError as e:
            _err(e)


@router.post("/batches/{batch_id}/hold", response_model=List[BatchGenealogyLinkResponse])
async def raise_batch_hold(
    batch_id: uuid.UUID,
    body: BatchHoldRequest,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:manage"))],
):
    """Raise a hold/recall on a batch — flags all genealogy links (TRC-03)."""
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.raise_hold(session, ctx.tenant_id, batch_id, body.hold_reason)
        except RefineryTradeError as e:
            _err(e)


# ── Trade Deals ───────────────────────────────────────────────────────────────

@router.get("/deals", response_model=List[TradeDealResponse])
async def list_deals(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:view"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.list_deals(session, ctx.tenant_id)


@router.post("/deals", response_model=TradeDealResponse, status_code=201)
async def create_deal(
    body: TradeDealCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.create_deal(session, ctx.tenant_id, **body.model_dump())


@router.post("/deals/{deal_id}/confirm", response_model=TradeDealResponse)
async def confirm_deal(
    deal_id: uuid.UUID,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.confirm_deal(session, ctx.tenant_id, deal_id)
        except RefineryTradeError as e:
            _err(e)


# ── Customs Entries ───────────────────────────────────────────────────────────

@router.get("/customs", response_model=List[CustomsEntryResponse])
async def list_customs(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:view"))],
    deal_id: Optional[uuid.UUID] = Query(None),
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.list_customs_entries(session, ctx.tenant_id, deal_id)


@router.post("/customs", response_model=CustomsEntryResponse, status_code=201)
async def create_customs_entry(
    body: CustomsEntryCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.create_customs_entry(session, ctx.tenant_id, **body.model_dump())


@router.patch("/customs/{entry_id}/status", response_model=CustomsEntryResponse)
async def update_customs_status(
    entry_id: uuid.UUID,
    body: CustomsStatusUpdate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.update_customs_status(
                session, ctx.tenant_id, entry_id,
                status=body.status,
                clearance_date=body.clearance_date,
                notes=body.notes,
            )
        except RefineryTradeError as e:
            _err(e)


# ── Batch Genealogy / Traceability ────────────────────────────────────────────

@router.post("/genealogy", response_model=BatchGenealogyLinkResponse, status_code=201)
async def create_genealogy_link(
    body: BatchGenealogyLinkCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.create_genealogy_link(session, ctx.tenant_id, **body.model_dump())


@router.get("/genealogy/backward/{batch_id}", response_model=List[BatchGenealogyLinkResponse])
async def backward_trace(
    batch_id: uuid.UUID,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:view"))],
):
    """Backward trace: where did this batch come from? (TRC-02)"""
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.backward_trace(session, ctx.tenant_id, batch_id)


@router.get("/genealogy/forward/{cargo_id}", response_model=List[BatchGenealogyLinkResponse])
async def forward_trace(
    cargo_id: uuid.UUID,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("refinery:view"))],
):
    """Forward trace: where did this cargo go? (TRC-02)"""
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.forward_trace(session, ctx.tenant_id, cargo_id)
