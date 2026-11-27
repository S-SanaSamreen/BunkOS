"""API router for Network domain (Agreements, Credit, Guarantees)."""
from datetime import date
from decimal import Decimal
from typing import Annotated, List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select

from app.core.database import tenant_session
from app.core.dependencies import TupleSessionContext, require_permission
from app.domains.net.models import (
    PartnerAgreement, BankGuarantee, SecurityDeposit, CreditProfile, TerritoryOutletMapping
)
from app.domains.net.schemas import (
    PartnerAgreementCreate, PartnerAgreementResponse,
    CreditProfileSet, CreditProfileResponse,
    BankGuaranteeCreate, BankGuaranteeResponse,
    SecurityDepositCreate, SecurityDepositResponse,
    TerritoryOutletMappingCreate, TerritoryOutletMappingResponse,
)
from app.domains.net.services import NetworkService, NetworkError

router = APIRouter(prefix="/network", tags=["Distribution Network"])
_svc = NetworkService()


def _err(e: NetworkError):
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.get("/agreements", response_model=List[PartnerAgreementResponse])
async def list_agreements(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:read"))],
    relationship_id: Optional[uuid.UUID] = Query(None),
):
    async with tenant_session(ctx.tenant_id) as session:
        query = select(PartnerAgreement).where(PartnerAgreement.tenant_id == ctx.tenant_id)
        if relationship_id:
            query = query.where(PartnerAgreement.relationship_id == relationship_id)
        res = await session.execute(query.order_by(PartnerAgreement.validity_start.desc()))
        return list(res.scalars().all())


@router.post("/agreements", response_model=PartnerAgreementResponse, status_code=201)
async def create_agreement(
    body: PartnerAgreementCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.create_agreement(
                session=session,
                tenant_id=ctx.tenant_id,
                relationship_id=body.relationship_id,
                agreement_number=body.agreement_number,
                agreement_type=body.agreement_type,
                validity_start=body.validity_start,
                validity_end=body.validity_end,
                product_scope=body.product_scope,
                terms_and_conditions=body.terms_and_conditions,
            )
        except NetworkError as e:
            _err(e)


@router.get("/credit-profiles/{partner_id}", response_model=Optional[CreditProfileResponse])
async def get_credit_profile(
    partner_id: uuid.UUID,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:read"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        query = select(CreditProfile).where(
            CreditProfile.tenant_id == ctx.tenant_id,
            CreditProfile.partner_id == partner_id,
        )
        res = await session.execute(query)
        return res.scalar_one_or_none()


@router.post("/credit-profiles", response_model=CreditProfileResponse, status_code=201)
async def set_credit_profile(
    body: CreditProfileSet,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.set_credit_profile(
            session=session,
            tenant_id=ctx.tenant_id,
            partner_id=body.partner_id,
            credit_limit=body.credit_limit,
            credit_days=body.credit_days,
            temp_limit=body.temp_limit,
            temp_expiry=body.temp_expiry,
        )


@router.get("/bank-guarantees", response_model=List[BankGuaranteeResponse])
async def list_bank_guarantees(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:read"))],
    partner_id: Optional[uuid.UUID] = Query(None),
):
    async with tenant_session(ctx.tenant_id) as session:
        query = select(BankGuarantee).where(BankGuarantee.tenant_id == ctx.tenant_id)
        if partner_id:
            query = query.where(BankGuarantee.partner_id == partner_id)
        res = await session.execute(query.order_by(BankGuarantee.expiry_date.desc()))
        return list(res.scalars().all())


@router.post("/bank-guarantees", response_model=BankGuaranteeResponse, status_code=201)
async def register_bank_guarantee(
    body: BankGuaranteeCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.register_bank_guarantee(
            session=session,
            tenant_id=ctx.tenant_id,
            partner_id=body.partner_id,
            bg_number=body.bg_number,
            issuing_bank=body.issuing_bank,
            amount=body.amount,
            valid_from=body.valid_from,
            expiry_date=body.expiry_date,
            claim_period_days=body.claim_period_days,
        )


@router.post("/security-deposits", response_model=SecurityDepositResponse, status_code=201)
async def register_security_deposit(
    body: SecurityDepositCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.register_security_deposit(
            session=session,
            tenant_id=ctx.tenant_id,
            partner_id=body.partner_id,
            reference_number=body.reference_number,
            amount=body.amount,
            deposit_date=body.deposit_date,
            interest_bearing=body.interest_bearing,
            interest_rate=body.interest_rate,
        )


@router.post("/territory-mappings", response_model=TerritoryOutletMappingResponse, status_code=201)
async def assign_territory(
    body: TerritoryOutletMappingCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("network:manage"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.assign_territory(
            session=session,
            tenant_id=ctx.tenant_id,
            region_id=body.region_id,
            node_id=body.node_id,
            effective_from=body.effective_from,
            effective_to=body.effective_to,
        )
