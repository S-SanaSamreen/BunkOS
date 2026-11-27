"""API router for Commercial Operations (COM): B2B Fleet, Cards, Contracts, Authorizations."""

from typing import Annotated, List, Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.database import tenant_session
from app.core.dependencies import TupleSessionContext, require_permission
from app.domains.com.schemas import (
    B2BAccountCreate,
    B2BAccountResponse,
    B2BLedgerEntryResponse,
    B2BPaymentCreate,
    BulkSupplyContractCreate,
    BulkSupplyContractResponse,
    FleetDispenseAuthCreate,
    FleetDispenseAuthResponse,
    FleetVehicleCreate,
    FleetVehicleResponse,
    FuelCardCreate,
    FuelCardResponse,
    FuelCardStatusUpdate,
)
from app.domains.com.services import CommercialError, CommercialService

router = APIRouter(prefix="/commercial-ops", tags=["Commercial Operations (B2B)"])
_svc = CommercialService()


def _err(e: CommercialError):
    raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.get("/accounts", response_model=List[B2BAccountResponse])
async def list_accounts(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("customer:read"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.list_b2b_accounts(session, ctx.tenant_id)


@router.post("/accounts", response_model=B2BAccountResponse, status_code=201)
async def create_account(
    body: B2BAccountCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("customer:portal"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.create_b2b_account(
            session=session,
            tenant_id=ctx.tenant_id,
            account_code=body.account_code,
            company_name=body.company_name,
            credit_limit=body.credit_limit,
            tax_id=body.tax_id,
            billing_cycle_days=body.billing_cycle_days,
        )


@router.get("/vehicles", response_model=List[FleetVehicleResponse])
async def list_vehicles(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("customer:read"))],
    account_id: Optional[uuid.UUID] = Query(None),
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.list_vehicles(session, ctx.tenant_id, account_id)


@router.post("/vehicles", response_model=FleetVehicleResponse, status_code=201)
async def register_vehicle(
    body: FleetVehicleCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("customer:portal"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.register_vehicle(
            session=session,
            tenant_id=ctx.tenant_id,
            account_id=body.account_id,
            registration_number=body.registration_number,
            vehicle_type=body.vehicle_type,
            allowed_product_codes=body.allowed_product_codes,
            monthly_limit_litres=body.monthly_limit_litres,
        )


@router.get("/cards", response_model=List[FuelCardResponse])
async def list_cards(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("customer:read"))],
    account_id: Optional[uuid.UUID] = Query(None),
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.list_fuel_cards(session, ctx.tenant_id, account_id)


@router.post("/cards", response_model=FuelCardResponse, status_code=201)
async def issue_card(
    body: FuelCardCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("customer:portal"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.issue_fuel_card(
            session=session,
            tenant_id=ctx.tenant_id,
            account_id=body.account_id,
            card_number=body.card_number,
            vehicle_id=body.vehicle_id,
            daily_limit_amount=body.daily_limit_amount,
        )


@router.patch("/cards/{card_id}/status", response_model=FuelCardResponse)
async def update_card_status(
    card_id: uuid.UUID,
    body: FuelCardStatusUpdate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("customer:portal"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.set_card_status(session, ctx.tenant_id, card_id, body.status)
        except CommercialError as e:
            _err(e)


@router.get("/contracts", response_model=List[BulkSupplyContractResponse])
async def list_contracts(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("customer:read"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.list_bulk_contracts(session, ctx.tenant_id)


@router.post("/contracts", response_model=BulkSupplyContractResponse, status_code=201)
async def create_contract(
    body: BulkSupplyContractCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("customer:portal"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.create_bulk_contract(
            session=session,
            tenant_id=ctx.tenant_id,
            account_id=body.account_id,
            product_id=body.product_id,
            contract_number=body.contract_number,
            committed_volume_kl=body.committed_volume_kl,
            contracted_rate_per_litre=body.contracted_rate_per_litre,
            valid_from=body.valid_from,
            valid_to=body.valid_to,
        )


@router.get("/authorizations", response_model=List[FleetDispenseAuthResponse])
async def list_authorizations(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("customer:read"))],
    account_id: Optional[uuid.UUID] = Query(None),
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.list_authorizations(session, ctx.tenant_id, account_id)


@router.post("/authorizations", response_model=FleetDispenseAuthResponse, status_code=201)
async def authorize_dispense(
    body: FleetDispenseAuthCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("customer:portal"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.authorize_and_capture_dispense(
                session=session,
                tenant_id=ctx.tenant_id,
                account_id=body.account_id,
                node_id=body.node_id,
                product_id=body.product_id,
                quantity_litres=body.quantity_litres,
                unit_price=body.unit_price,
                vehicle_id=body.vehicle_id,
                card_id=body.card_id,
            )
        except CommercialError as e:
            _err(e)


@router.get("/ledger/{account_id}", response_model=List[B2BLedgerEntryResponse])
async def get_ledger(
    account_id: uuid.UUID,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("customer:read"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        return await _svc.get_b2b_ledger(session, ctx.tenant_id, account_id)


@router.post("/payments", response_model=B2BLedgerEntryResponse, status_code=201)
async def record_payment(
    body: B2BPaymentCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("customer:portal"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        try:
            return await _svc.record_b2b_payment(
                session=session,
                tenant_id=ctx.tenant_id,
                account_id=body.account_id,
                amount=body.amount,
                reference_number=body.reference_number,
            )
        except CommercialError as e:
            _err(e)
