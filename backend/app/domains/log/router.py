"""FastAPI router for Supply & Logistics (Phase 4)."""

from __future__ import annotations

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.domains.log import service
from app.domains.log.models import LoadingStatus, TripStatus
from app.domains.log.schemas import (
    CustodyTransferCreate,
    CustodyTransferRead,
    TerminalLoadingCreate,
    TerminalLoadingRead,
    TransitLossRead,
    TransitLossUpdate,
    TripDispatchUpdate,
    TripOrderCreate,
    TripOrderRead,
    TripStatusUpdate,
)
from app.domains.platform.auth import get_current_user, require_permission

router = APIRouter(prefix="/logistics", tags=["logistics"])


# ---------------------------------------------------------------------------
# Terminal Loadings
# ---------------------------------------------------------------------------

@router.get("/loadings", response_model=List[TerminalLoadingRead])
def list_loadings(
    current_user=Depends(require_permission("logistics:view")),
    db: Session = Depends(get_db),
):
    return service.list_loadings(db, current_user["tenant_id"])


@router.post("/loadings", response_model=TerminalLoadingRead, status_code=status.HTTP_201_CREATED)
def create_loading(
    payload: TerminalLoadingCreate,
    current_user=Depends(require_permission("logistics:manage")),
    db: Session = Depends(get_db),
):
    try:
        obj = service.create_loading(db, current_user["tenant_id"], current_user["user_id"], payload)
        db.commit()
        return obj
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/loadings/{loading_id}/status", response_model=TerminalLoadingRead)
def update_loading_status(
    loading_id: uuid.UUID,
    status_val: LoadingStatus,
    current_user=Depends(require_permission("logistics:manage")),
    db: Session = Depends(get_db),
):
    try:
        obj = service.update_loading_status(db, current_user["tenant_id"], loading_id, status_val)
        db.commit()
        return obj
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc))


# ---------------------------------------------------------------------------
# Trip Orders
# ---------------------------------------------------------------------------

@router.get("/trips", response_model=List[TripOrderRead])
def list_trips(
    current_user=Depends(require_permission("logistics:view")),
    db: Session = Depends(get_db),
):
    return service.list_trips(db, current_user["tenant_id"])


@router.post("/trips", response_model=TripOrderRead, status_code=status.HTTP_201_CREATED)
def create_trip(
    payload: TripOrderCreate,
    current_user=Depends(require_permission("logistics:dispatch")),
    db: Session = Depends(get_db),
):
    try:
        obj = service.create_trip(db, current_user["tenant_id"], payload)
        db.commit()
        return obj
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/trips/{trip_id}/dispatch", response_model=TripOrderRead)
def dispatch_trip(
    trip_id: uuid.UUID,
    payload: TripDispatchUpdate,
    current_user=Depends(require_permission("logistics:dispatch")),
    db: Session = Depends(get_db),
):
    try:
        obj = service.dispatch_trip(
            db, current_user["tenant_id"], trip_id, current_user["user_id"], payload
        )
        db.commit()
        return obj
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/trips/{trip_id}/status", response_model=TripOrderRead)
def update_trip_status(
    trip_id: uuid.UUID,
    payload: TripStatusUpdate,
    current_user=Depends(require_permission("logistics:trip")),
    db: Session = Depends(get_db),
):
    try:
        obj = service.update_trip_status(db, current_user["tenant_id"], trip_id, payload)
        db.commit()
        return obj
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# Custody Transfer
# ---------------------------------------------------------------------------

@router.get("/custody", response_model=List[CustodyTransferRead])
def list_custody(
    current_user=Depends(require_permission("logistics:view")),
    db: Session = Depends(get_db),
):
    return service.list_custody_records(db, current_user["tenant_id"])


@router.post("/custody", response_model=CustodyTransferRead, status_code=status.HTTP_201_CREATED)
def create_custody(
    payload: CustodyTransferCreate,
    current_user=Depends(require_permission("logistics:receive")),
    db: Session = Depends(get_db),
):
    try:
        transfer, _ = service.create_custody_transfer(db, current_user["tenant_id"], payload)
        db.commit()
        return transfer
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# Transit Loss Records
# ---------------------------------------------------------------------------

@router.get("/transit-losses", response_model=List[TransitLossRead])
def list_transit_losses(
    current_user=Depends(require_permission("logistics:view")),
    db: Session = Depends(get_db),
):
    return service.list_transit_losses(db, current_user["tenant_id"])


@router.patch("/transit-losses/{loss_id}/notes", response_model=TransitLossRead)
def update_loss_notes(
    loss_id: uuid.UUID,
    payload: TransitLossUpdate,
    current_user=Depends(require_permission("logistics:manage")),
    db: Session = Depends(get_db),
):
    try:
        obj = service.update_investigation_notes(
            db, current_user["tenant_id"], loss_id, payload
        )
        db.commit()
        return obj
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc))
