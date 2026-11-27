"""Service layer for Supply & Logistics (Phase 4).

All functions receive an `AsyncSession` and the tenant_id of the
current user. They perform the necessary database operations, enforce
row-level security, and raise ValueError with clear messages.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.log.models import (
    TerminalLoading,
    TankerTripOrder,
    CustodyTransferRecord,
    TransitLossRecord,
    LoadingStatus,
    TripStatus,
    TransferOutcome,
)
from app.domains.log.schemas import (
    TerminalLoadingCreate,
    TripOrderCreate,
    TripDispatchUpdate,
    TripStatusUpdate,
    CustodyTransferCreate,
    TransitLossUpdate,
)


def _ensure_tenant(obj, tenant_id: uuid.UUID):
    """Guard that the object's tenant matches the caller's tenant."""
    if obj.tenant_id != tenant_id:
        raise ValueError("Object does not belong to the current tenant")


# ---------------------------------------------------------------------------
# Terminal Loading operations
# ---------------------------------------------------------------------------

async def list_loadings(db: AsyncSession, tenant_id: uuid.UUID) -> List[TerminalLoading]:
    res = await db.execute(
        select(TerminalLoading)
        .where(TerminalLoading.tenant_id == tenant_id)
        .order_by(TerminalLoading.created_at.desc())
    )
    return list(res.scalars().all())


async def create_loading(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    payload: TerminalLoadingCreate,
) -> TerminalLoading:
    loading = TerminalLoading(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        loading_number=payload.loading_number,
        terminal_node_id=payload.terminal_node_id,
        product_id=payload.product_id,
        loaded_qty_kl=payload.loaded_qty_kl,
        density_at_loading=payload.density_at_loading,
        vehicle_number=payload.vehicle_number,
        driver_name=payload.driver_name,
        driver_license=payload.driver_license,
        loading_date=payload.loading_date,
        seal_number=payload.seal_number,
        created_by=user_id,
        status=LoadingStatus.PENDING,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(loading)
    await db.flush()
    return loading


async def update_loading_status(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    loading_id: uuid.UUID,
    status_val: LoadingStatus,
) -> TerminalLoading:
    loading = await db.get(TerminalLoading, loading_id)
    if not loading:
        raise ValueError("Loading record not found")
    _ensure_tenant(loading, tenant_id)
    loading.status = status_val
    loading.updated_at = datetime.now(timezone.utc)
    await db.flush()
    return loading


# ---------------------------------------------------------------------------
# Trip Order operations
# ---------------------------------------------------------------------------

async def list_trips(db: AsyncSession, tenant_id: uuid.UUID) -> List[TankerTripOrder]:
    res = await db.execute(
        select(TankerTripOrder)
        .where(TankerTripOrder.tenant_id == tenant_id)
        .order_by(TankerTripOrder.created_at.desc())
    )
    return list(res.scalars().all())


async def create_trip(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    payload: TripOrderCreate,
) -> TankerTripOrder:
    loading = await db.get(TerminalLoading, payload.loading_id)
    if not loading:
        raise ValueError("Referenced loading not found")
    _ensure_tenant(loading, tenant_id)

    trip = TankerTripOrder(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        trip_number=payload.trip_number,
        loading_id=loading.id,
        destination_node_id=payload.destination_node_id,
        planned_qty_kl=payload.planned_qty_kl,
        origin_location=payload.origin_location,
        destination_location=payload.destination_location,
        estimated_arrival=payload.estimated_arrival,
        status=TripStatus.PLANNED,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(trip)
    await db.flush()
    return trip


async def dispatch_trip(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    trip_id: uuid.UUID,
    dispatcher_id: uuid.UUID,
    payload: TripDispatchUpdate,
) -> TankerTripOrder:
    trip = await db.get(TankerTripOrder, trip_id)
    if not trip:
        raise ValueError("Trip not found")
    _ensure_tenant(trip, tenant_id)

    if payload.dispatched_qty_kl is not None:
        trip.dispatched_qty_kl = payload.dispatched_qty_kl
    if payload.actual_departure is not None:
        trip.actual_departure = payload.actual_departure
    if payload.dispatch_notes is not None:
        trip.dispatch_notes = payload.dispatch_notes
    trip.dispatcher_id = dispatcher_id
    trip.status = TripStatus.DISPATCHED
    trip.updated_at = datetime.now(timezone.utc)
    await db.flush()
    return trip


async def update_trip_status(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    trip_id: uuid.UUID,
    payload: TripStatusUpdate,
) -> TankerTripOrder:
    trip = await db.get(TankerTripOrder, trip_id)
    if not trip:
        raise ValueError("Trip not found")
    _ensure_tenant(trip, tenant_id)

    trip.status = payload.status
    if payload.actual_arrival:
        trip.actual_arrival = payload.actual_arrival
    trip.updated_at = datetime.now(timezone.utc)
    await db.flush()
    return trip


# ---------------------------------------------------------------------------
# Custody Transfer & Transit Loss operations
# ---------------------------------------------------------------------------

async def list_custody_records(db: AsyncSession, tenant_id: uuid.UUID) -> List[CustodyTransferRecord]:
    res = await db.execute(
        select(CustodyTransferRecord)
        .where(CustodyTransferRecord.tenant_id == tenant_id)
        .order_by(CustodyTransferRecord.created_at.desc())
    )
    return list(res.scalars().all())


async def create_custody_transfer(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    payload: CustodyTransferCreate,
) -> Tuple[CustodyTransferRecord, bool]:
    trip = await db.get(TankerTripOrder, payload.trip_id)
    if not trip:
        raise ValueError("Trip not found")
    _ensure_tenant(trip, tenant_id)

    record_id = uuid.uuid4()
    record = CustodyTransferRecord(
        id=record_id,
        tenant_id=tenant_id,
        transfer_number=payload.transfer_number,
        trip_id=trip.id,
        receiving_node_id=payload.receiving_node_id,
        received_qty_kl=payload.received_qty_kl,
        density_at_receipt=payload.density_at_receipt,
        temperature_celsius=payload.temperature_celsius,
        outcome=payload.outcome,
        rejection_reason=payload.rejection_reason,
        received_by=payload.received_by,
        transfer_date=payload.transfer_date,
        seal_intact=payload.seal_intact,
        created_at=datetime.now(timezone.utc),
    )
    db.add(record)
    await db.flush()

    # Reconcile quantity loaded vs received and record TransitLossRecord (LOG-06)
    loading = await db.get(TerminalLoading, trip.loading_id)
    loaded_qty = float(trip.dispatched_qty_kl) if trip.dispatched_qty_kl else (float(loading.loaded_qty_kl) if loading else float(payload.received_qty_kl))
    received_qty = float(payload.received_qty_kl)
    loss_qty = max(0.0, round(loaded_qty - received_qty, 4))
    loss_pct = round(((loaded_qty - received_qty) / loaded_qty) * 100, 4) if loaded_qty > 0 else 0.0
    loss_pct_clamped = min(100.0, max(0.0, loss_pct))
    allowable_pct = 0.5
    is_excess = loss_pct > allowable_pct

    transit_loss = TransitLossRecord(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        custody_id=record.id,
        loaded_qty_kl=loaded_qty,
        received_qty_kl=received_qty,
        loss_qty_kl=loss_qty,
        loss_pct=loss_pct_clamped,
        allowable_loss_pct=allowable_pct,
        is_excess=is_excess,
        investigation_notes=f"Excess transit loss: {loss_pct}% exceeds allowable {allowable_pct}% threshold." if is_excess else None,
        created_at=datetime.now(timezone.utc),
    )
    db.add(transit_loss)

    # Transition trip to DELIVERED
    trip.status = TripStatus.DELIVERED
    trip.actual_arrival = payload.transfer_date
    trip.updated_at = datetime.now(timezone.utc)
    await db.flush()

    return record, False


async def list_transit_losses(db: AsyncSession, tenant_id: uuid.UUID) -> List[TransitLossRecord]:
    res = await db.execute(
        select(TransitLossRecord)
        .where(TransitLossRecord.tenant_id == tenant_id)
        .order_by(TransitLossRecord.created_at.desc())
    )
    return list(res.scalars().all())


async def update_investigation_notes(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    loss_id: uuid.UUID,
    payload: TransitLossUpdate,
) -> TransitLossRecord:
    loss = await db.get(TransitLossRecord, loss_id)
    if not loss:
        raise ValueError("Transit loss record not found")
    _ensure_tenant(loss, tenant_id)

    loss.investigation_notes = payload.investigation_notes
    await db.flush()
    return loss
