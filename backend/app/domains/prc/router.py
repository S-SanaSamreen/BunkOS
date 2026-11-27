"""API router for Pricing and Taxation (PRC)."""
from datetime import date
from decimal import Decimal
from typing import Annotated, List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select

from app.core.database import tenant_session
from app.core.dependencies import TupleSessionContext, require_permission
from app.domains.prc.models import PriceBuildUp, TaxRule, MarginSchedule
from app.domains.prc.schemas import (
    PriceBuildUpCreate, PriceBuildUpResponse,
    TaxRuleCreate, TaxRuleResponse,
    MarginScheduleCreate, MarginScheduleResponse,
    PriceCalculationRequest, PriceCalculationResponse,
)
from app.domains.prc.services import PricingService, PricingError

router = APIRouter(prefix="/pricing", tags=["Pricing & Taxation"])
_svc = PricingService()


def _err(e: PricingError):
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.get("/buildups", response_model=List[PriceBuildUpResponse])
async def list_price_buildups(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:read"))],
    product_id: Optional[uuid.UUID] = Query(None),
    location_node_id: Optional[uuid.UUID] = Query(None),
):
    async with tenant_session(ctx.tenant_id) as session:
        query = select(PriceBuildUp).where(PriceBuildUp.tenant_id == ctx.tenant_id)
        if product_id:
            query = query.where(PriceBuildUp.product_id == product_id)
        if location_node_id:
            query = query.where(PriceBuildUp.location_node_id == location_node_id)
        res = await session.execute(query.order_by(PriceBuildUp.effective_from.desc()))
        return list(res.scalars().all())


@router.post("/buildups", response_model=PriceBuildUpResponse, status_code=201)
async def create_price_buildup(
    body: PriceBuildUpCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.create_price_build_up(
                session=session,
                tenant_id=ctx.tenant_id,
                product_id=body.product_id,
                location_node_id=body.location_node_id,
                base_rate=body.base_rate,
                freight_rate=body.freight_rate,
                dealer_margin=body.dealer_margin,
                effective_from=body.effective_from,
                approved_by=ctx.user_id,
            )
        except PricingError as e:
            _err(e)


@router.get("/tax-rules", response_model=List[TaxRuleResponse])
async def list_tax_rules(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:read"))],
    jurisdiction_code: Optional[str] = Query(None),
    product_id: Optional[uuid.UUID] = Query(None),
):
    async with tenant_session(ctx.tenant_id) as session:
        query = select(TaxRule).where(TaxRule.tenant_id == ctx.tenant_id)
        if jurisdiction_code:
            query = query.where(TaxRule.jurisdiction_code == jurisdiction_code)
        if product_id:
            query = query.where(TaxRule.product_id == product_id)
        res = await session.execute(query.order_by(TaxRule.effective_from.desc()))
        return list(res.scalars().all())


@router.post("/tax-rules", response_model=TaxRuleResponse, status_code=201)
async def create_tax_rule(
    body: TaxRuleCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.create_tax_rule(
            session=session,
            tenant_id=ctx.tenant_id,
            jurisdiction_code=body.jurisdiction_code,
            product_id=body.product_id,
            tax_type=body.tax_type,
            rate_type=body.rate_type,
            rate_value=body.rate_value,
            effective_from=body.effective_from,
            effective_to=body.effective_to,
        )


@router.get("/margin-schedules", response_model=List[MarginScheduleResponse])
async def list_margin_schedules(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:read"))],
    product_id: Optional[uuid.UUID] = Query(None),
):
    async with tenant_session(ctx.tenant_id) as session:
        query = select(MarginSchedule).where(MarginSchedule.tenant_id == ctx.tenant_id)
        if product_id:
            query = query.where(MarginSchedule.product_id == product_id)
        res = await session.execute(query.order_by(MarginSchedule.slab_min_kl.asc()))
        return list(res.scalars().all())


@router.post("/margin-schedules", response_model=MarginScheduleResponse, status_code=201)
async def create_margin_schedule(
    body: MarginScheduleCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.create_margin_schedule(
            session=session,
            tenant_id=ctx.tenant_id,
            product_id=body.product_id,
            slab_min_kl=body.slab_min_kl,
            slab_max_kl=body.slab_max_kl,
            margin_rate_per_litre=body.margin_rate_per_litre,
            effective_from=body.effective_from,
            effective_to=body.effective_to,
        )


@router.post("/calculate", response_model=PriceCalculationResponse)
async def calculate_pricing(
    body: PriceCalculationRequest,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:read"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.calculate_order_pricing(
                session=session,
                tenant_id=ctx.tenant_id,
                product_id=body.product_id,
                location_node_id=body.location_node_id,
                jurisdiction_code=body.jurisdiction_code,
                quantity_litres=body.quantity_litres,
            )
        except PricingError as e:
            _err(e)
