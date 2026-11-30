"""FastAPI router for Supply & Logistics (Phase 4)."""

from __future__ import annotations

from typing import Annotated, List
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db, tenant_session
from app.core.dependencies import TupleSessionContext, require_permission
from app.domains.log import service
from app.domains.log.models import LoadingStatus, TripStatus
from app.domains.log.schemas import (
    CustodyTransferCreate,
    CustodyTransferRead,
    DriverCreate,
    DriverRead,
    FreightInvoiceCreate,
    FreightInvoiceRead,
    FreightRateCreate,
    FreightRateRead,
    ProofOfDeliveryCreate,
    ProofOfDeliveryRead,
    TankTruckCreate,
    TankTruckRead,
    TerminalLoadingCreate,
    TerminalLoadingRead,
    TransitLossRead,
    TransitLossUpdate,
    TransporterCreate,
    TransporterRead,
    TripAssignFleet,
    TripDispatchUpdate,
    TripOrderCreate,
    TripOrderRead,
    TripStatusUpdate,
)

router = APIRouter(prefix="/logistics", tags=["Supply & Logistics"])


# ---------------------------------------------------------------------------
# Terminal Loadings
# ---------------------------------------------------------------------------

@router.get("/loadings", response_model=List[TerminalLoadingRead])
async def list_loadings(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:view"))],
    db: AsyncSession = Depends(get_db),
):
    return await service.list_loadings(db, ctx.tenant_id)


@router.post("/loadings", response_model=TerminalLoadingRead, status_code=status.HTTP_201_CREATED)
async def create_loading(
    payload: TerminalLoadingCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:manage"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.create_loading(db, ctx.tenant_id, ctx.user_id, payload)
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/loadings/{loading_id}/status", response_model=TerminalLoadingRead)
async def update_loading_status(
    loading_id: uuid.UUID,
    status_val: LoadingStatus,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:manage"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.update_loading_status(db, ctx.tenant_id, loading_id, status_val)
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=404, detail=str(exc))


# ---------------------------------------------------------------------------
# Trip Orders
# ---------------------------------------------------------------------------

@router.get("/trips", response_model=List[TripOrderRead])
async def list_trips(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:view"))],
    db: AsyncSession = Depends(get_db),
):
    return await service.list_trips(db, ctx.tenant_id)


@router.post("/trips", response_model=TripOrderRead, status_code=status.HTTP_201_CREATED)
async def create_trip(
    payload: TripOrderCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:dispatch"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.create_trip(db, ctx.tenant_id, payload)
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/trips/{trip_id}/dispatch", response_model=TripOrderRead)
async def dispatch_trip(
    trip_id: uuid.UUID,
    payload: TripDispatchUpdate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:dispatch"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.dispatch_trip(
            db, ctx.tenant_id, trip_id, ctx.user_id, payload
        )
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/trips/{trip_id}/status", response_model=TripOrderRead)
async def update_trip_status(
    trip_id: uuid.UUID,
    payload: TripStatusUpdate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:trip"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.update_trip_status(db, ctx.tenant_id, trip_id, payload)
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# Custody Transfer
# ---------------------------------------------------------------------------

@router.get("/custody", response_model=List[CustodyTransferRead])
async def list_custody(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:view"))],
    db: AsyncSession = Depends(get_db),
):
    return await service.list_custody_records(db, ctx.tenant_id)


@router.post("/custody", response_model=CustodyTransferRead, status_code=status.HTTP_201_CREATED)
async def create_custody(
    payload: CustodyTransferCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:receive"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        transfer, _ = await service.create_custody_transfer(db, ctx.tenant_id, payload)
        await db.commit()
        return transfer
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# Transit Loss Records
# ---------------------------------------------------------------------------

@router.get("/transit-losses", response_model=List[TransitLossRead])
async def list_transit_losses(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:view"))],
    db: AsyncSession = Depends(get_db),
):
    return await service.list_transit_losses(db, ctx.tenant_id)


@router.patch("/transit-losses/{loss_id}/notes", response_model=TransitLossRead)
async def update_loss_notes(
    loss_id: uuid.UUID,
    payload: TransitLossUpdate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:manage"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.update_investigation_notes(
            db, ctx.tenant_id, loss_id, payload
        )
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=404, detail=str(exc))


# ---------------------------------------------------------------------------
# Fleet Registry
# ---------------------------------------------------------------------------

@router.get("/transporters", response_model=List[TransporterRead])
async def list_transporters(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:view"))],
    db: AsyncSession = Depends(get_db),
):
    return await service.list_transporters(db, ctx.tenant_id)


@router.post("/transporters", response_model=TransporterRead, status_code=status.HTTP_201_CREATED)
async def create_transporter(
    payload: TransporterCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:manage"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.create_transporter(db, ctx.tenant_id, payload)
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/trucks", response_model=List[TankTruckRead])
async def list_trucks(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:view"))],
    db: AsyncSession = Depends(get_db),
):
    return await service.list_trucks(db, ctx.tenant_id)


@router.post("/trucks", response_model=TankTruckRead, status_code=status.HTTP_201_CREATED)
async def create_truck(
    payload: TankTruckCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:manage"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.create_truck(db, ctx.tenant_id, payload)
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/drivers", response_model=List[DriverRead])
async def list_drivers(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:view"))],
    db: AsyncSession = Depends(get_db),
):
    return await service.list_drivers(db, ctx.tenant_id)


@router.post("/drivers", response_model=DriverRead, status_code=status.HTTP_201_CREATED)
async def create_driver(
    payload: DriverCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:manage"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.create_driver(db, ctx.tenant_id, payload)
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/trips/{trip_id}/assign-fleet", response_model=TripOrderRead)
async def assign_fleet(
    trip_id: uuid.UUID,
    payload: TripAssignFleet,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:dispatch"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.assign_fleet_to_trip(db, ctx.tenant_id, trip_id, payload)
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# Proof of Delivery
# ---------------------------------------------------------------------------

@router.post("/pod", response_model=ProofOfDeliveryRead, status_code=status.HTTP_201_CREATED)
async def create_pod(
    payload: ProofOfDeliveryCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:receive"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.create_pod(db, ctx.tenant_id, payload)
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# Freight Rates & Invoices
# ---------------------------------------------------------------------------

@router.get("/freight/rates", response_model=List[FreightRateRead])
async def list_freight_rates(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:view"))],
    db: AsyncSession = Depends(get_db),
):
    return await service.list_freight_rates(db, ctx.tenant_id)


@router.post("/freight/rates", response_model=FreightRateRead, status_code=status.HTTP_201_CREATED)
async def create_freight_rate(
    payload: FreightRateCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:manage"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.create_freight_rate(db, ctx.tenant_id, payload)
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/freight/invoices", response_model=List[FreightInvoiceRead])
async def list_freight_invoices(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:view"))],
    db: AsyncSession = Depends(get_db),
):
    return await service.list_freight_invoices(db, ctx.tenant_id)


@router.post("/freight/invoices", response_model=FreightInvoiceRead, status_code=status.HTTP_201_CREATED)
async def create_freight_invoice(
    payload: FreightInvoiceCreate,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:manage"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.create_freight_invoice(db, ctx.tenant_id, payload)
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/freight/invoices/{invoice_id}/approve", response_model=FreightInvoiceRead)
async def approve_freight_invoice(
    invoice_id: uuid.UUID,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("logistics:manage"))],
    db: AsyncSession = Depends(get_db),
):
    try:
        obj = await service.approve_freight_invoice(db, ctx.tenant_id, invoice_id)
        await db.commit()
        return obj
    except ValueError as exc:
        await db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
