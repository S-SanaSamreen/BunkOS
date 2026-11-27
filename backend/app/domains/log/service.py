"""Service layer for Supply & Logistics (Phase 4).

All functions receive a SQLAlchemy `Session` and the tenant_id of the
current user (extracted from the RBAC token). They perform the necessary
CRUD operations, enforce row‑level security via the `tenant_id` filter, and
raise `ValueError` with clear messages for the router to translate into HTTP
errors.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import List

from sqlalchemy.orm import Session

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
    LoadingStatusUpdate,
    TripOrderCreate,
    TripDispatchUpdate,
    TripStatusUpdate,
    CustodyTransferCreate,
    TransitLossUpdate,
)

# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def _ensure_tenant(obj, tenant_id: uuid.UUID):
    """Guard that the object's tenant matches the caller's tenant.

    Raises:
        ValueError: if the tenant does not match.
    """
    if obj.tenant_id != tenant_id:
        raise ValueError("Object does not belong to the current tenant")

# ---------------------------------------------------------------------------
# Terminal Loading operations
# ---------------------------------------------------------------------------

def list_loadings(db: Session, tenant_id: uuid.UUID) -> List[TerminalLoading]:
    return db.query(TerminalLoading).filter(TerminalLoading.tenant_id == tenant_id).all()


def create_loading(
    db: Session,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    payload: TerminalLoadingCreate,
) -> TerminalLoading:
    # Ensure unique loading_number per tenant (the DB has a unique constraint).
    loading = TerminalLoading(
        tenant_id=tenant_id,
        loading_number=payload.loading_number,
        terminal_node_id=uuid.UUID(payload.terminal_node_id),
        product_id=uuid.UUID(payload.product_id),
        loaded_qty_kl=payload.loaded_qty_kl,
        density_at_loading=payload.density_at_loading,
        vehicle_number=payload.vehicle_number,
        driver_name=payload.driver_name,
        driver_license=payload.driver_license,
        loading_date=payload.loading_date,
        seal_number=payload.seal_number,
        created_by=user_id,
        status=LoadingStatus.PENDING,
    )
    db.add(loading)
    db.flush()  # populate PK
    return loading


def update_loading_status(
    db: Session,
    tenant_id: uuid.UUID,
    loading_id: uuid.UUID,
    status_val: LoadingStatus,
) -> TerminalLoading:
    loading = db.get(TerminalLoading, loading_id)
    if not loading:
        raise ValueError("Loading record not found")
    _ensure_tenant(loading, tenant_id)
    loading.status = status_val
    db.flush()
    return loading

# ---------------------------------------------------------------------------
# Trip Order operations
# ---------------------------------------------------------------------------

def list_trips(db: Session, tenant_id: uuid.UUID) -> List[TankerTripOrder]:
    return db.query(TankerTripOrder).filter(TankerTripOrder.tenant_id == tenant_id).all()


def create_trip(db: Session, tenant_id: uuid.UUID, payload: TripOrderCreate) -> TankerTripOrder:
    # Verify referenced loading exists and belongs to tenant
    loading = db.get(TerminalLoading, uuid.UUID(payload.loading_id))
    if not loading:
        raise ValueError("Referenced loading not found")
    _ensure_tenant(loading, tenant_id)
    trip = TankerTripOrder(
        tenant_id=tenant_id,
        trip_number=payload.trip_number,
        loading_id=loading.id,
        destination_node_id=uuid.UUID(payload.destination_node_id),
        planned_qty_kl=payload.planned_qty_kl,
        origin_location=payload.origin_location,
        destination_location=payload.destination_location,
        estimated_arrival=payload.estimated_arrival,
        status=TripStatus.PLANNED,
    )
    db.add(trip)
    db.flush()
    return trip


def dispatch_trip(
    db: Session,
    tenant_id: uuid.UUID,
    trip_id: uuid.UUID,
    dispatcher_id: uuid.UUID,
    payload: TripDispatchUpdate,
) -> TankerTripOrder:
    trip = db.get(TankerTripOrder, trip_id)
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
    db.flush()
    return trip


def update_trip_status(
    db: Session,
    tenant_id: uuid.UUID,
    trip_id: uuid.UUID,
    payload: TripStatusUpdate,
) -> TankerTripOrder:
    trip = db.get(TankerTripOrder, trip_id)
    if not trip:
        raise ValueError("Trip not found")
    _ensure_tenant(trip, tenant_id)
    trip.status = payload.status
    if payload.actual_arrival:
        trip.actual_arrival = payload.actual_arrival
    db.flush()
    return trip

# ---------------------------------------------------------------------------
# Custody Transfer operations
# ---------------------------------------------------------------------------

def list_custody_records(db: Session, tenant_id: uuid.UUID) -> List[CustodyTransferRecord]:
    return (
        db.query(CustodyTransferRecord)
        .filter(CustodyTransferRecord.tenant_id == tenant_id)
        .all()
    )


def create_custody_transfer(
    db: Session,
    tenant_id: uuid.UUID,
    payload: CustodyTransferCreate,
) -> tuple[CustodyTransferRecord, bool]:
    # Verify the trip belongs to tenant
    trip = db.get(TankerTripOrder, uuid.UUID(payload.trip_id))
    if not trip:
        raise ValueError("Trip not found")
    _ensure_tenant(trip, tenant_id)
    record = CustodyTransferRecord(
        tenant_id=tenant_id,
        transfer_number=payload.transfer_number,
        trip_id=trip.id,
        receiving_node_id=uuid.UUID(payload.receiving_node_id),
        received_qty_kl=payload.received_qty_kl,
        density_at_receipt=payload.density_at_receipt,
        temperature_celsius=payload.temperature_celsius,
        outcome=payload.outcome,
        rejection_reason=payload.rejection_reason,
        received_by=uuid.UUID(payload.received_by),
        transfer_date=payload.transfer_date,
        seal_intact=payload.seal_intact,
    )
    db.add(record)
    db.flush()
    # No extra business rule for now – return False for "was existing" flag
    return record, False

# ---------------------------------------------------------------------------
# Transit Loss operations
# ---------------------------------------------------------------------------

def list_transit_losses(db: Session, tenant_id: uuid.UUID) -> List[TransitLossRecord]:
    return (
        db.query(TransitLossRecord)
        .filter(TransitLossRecord.tenant_id == tenant_id)
        .all()
    )


def update_investigation_notes(
    db: Session,
    tenant_id: uuid.UUID,
    loss_id: uuid.UUID,
    payload: TransitLossUpdate,
) -> TransitLossRecord:
    loss = db.get(TransitLossRecord, loss_id)
    if not loss:
        raise ValueError("Transit loss record not found")
    _ensure_tenant(loss, tenant_id)
    loss.investigation_notes = payload.investigation_notes
    db.flush()
    return loss

# ---------------------------------------------------------------------------
# Additional helper – compute loss percentage on insert (used by the router if needed)
# ---------------------------------------------------------------------------

def _compute_loss_pct(loaded: float, received: float) -> float:
    if loaded == 0:
        return 0.0
    return round(((loaded - received) / loaded) * 100, 4)

"""Exported names for import convenience"""
__all__ = [
    "list_loadings",
    "create_loading",
    "update_loading_status",
    "list_trips",
    "create_trip",
    "dispatch_trip",
    "update_trip_status",
    "list_custody_records",
    "create_custody_transfer",
    "list_transit_losses",
    "update_investigation_notes",
]
