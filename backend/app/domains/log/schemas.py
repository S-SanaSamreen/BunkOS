"""Pydantic schemas for the Supply & Logistics (Phase 4) domain.

These schemas are used by the FastAPI router (`app/domains/log/router.py`) for request
validation and response models. They mirror the SQLAlchemy models defined in
`app/domains/log/models.py`.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, validator

from app.domains.log.models import LoadingStatus, TripStatus, TransferOutcome

# ---------------------------------------------------------------------------
# Terminal Loading schemas
# ---------------------------------------------------------------------------

class TerminalLoadingBase(BaseModel):
    loading_number: str = Field(..., max_length=50)
    terminal_node_id: str
    product_id: str
    loaded_qty_kl: float
    density_at_loading: Optional[float] = None
    vehicle_number: str
    driver_name: str
    driver_license: Optional[str] = None
    loading_date: datetime
    seal_number: Optional[str] = None

class TerminalLoadingCreate(TerminalLoadingBase):
    pass

class TerminalLoadingRead(TerminalLoadingBase):
    id: str
    tenant_id: str
    status: LoadingStatus
    created_by: str
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True

# ---------------------------------------------------------------------------
# Loading status update payload
# ---------------------------------------------------------------------------

class LoadingStatusUpdate(BaseModel):
    status_val: LoadingStatus

# ---------------------------------------------------------------------------
# Trip Order schemas
# ---------------------------------------------------------------------------

class TripOrderBase(BaseModel):
    trip_number: str = Field(..., max_length=50)
    loading_id: str
    destination_node_id: str
    planned_qty_kl: float
    origin_location: Optional[str] = None
    destination_location: Optional[str] = None
    estimated_arrival: Optional[datetime] = None

class TripOrderCreate(TripOrderBase):
    pass

class TripOrderRead(TripOrderBase):
    id: str
    tenant_id: str
    dispatched_qty_kl: Optional[float] = None
    actual_departure: Optional[datetime] = None
    actual_arrival: Optional[datetime] = None
    status: TripStatus
    dispatcher_id: Optional[str] = None
    dispatch_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True

# ---------------------------------------------------------------------------
# Trip dispatch payload
# ---------------------------------------------------------------------------

class TripDispatchUpdate(BaseModel):
    dispatched_qty_kl: Optional[float] = None
    actual_departure: Optional[datetime] = None
    dispatch_notes: Optional[str] = None
    dispatcher_id: Optional[str] = None

# ---------------------------------------------------------------------------
# Trip status update payload
# ---------------------------------------------------------------------------

class TripStatusUpdate(BaseModel):
    status: TripStatus
    actual_arrival: Optional[datetime] = None

# ---------------------------------------------------------------------------
# Custody Transfer schemas
# ---------------------------------------------------------------------------

class CustodyTransferBase(BaseModel):
    transfer_number: str = Field(..., max_length=50)
    trip_id: str
    receiving_node_id: str
    received_qty_kl: float
    density_at_receipt: Optional[float] = None
    temperature_celsius: Optional[float] = None
    outcome: TransferOutcome = TransferOutcome.ACCEPTED
    rejection_reason: Optional[str] = None
    received_by: str
    transfer_date: datetime
    seal_intact: bool = True

class CustodyTransferCreate(CustodyTransferBase):
    pass

class CustodyTransferRead(CustodyTransferBase):
    id: str
    tenant_id: str
    created_at: datetime

    class Config:
        orm_mode = True

# ---------------------------------------------------------------------------
# Transit Loss schemas
# ---------------------------------------------------------------------------

class TransitLossBase(BaseModel):
    custody_id: str
    loaded_qty_kl: float
    received_qty_kl: float
    loss_qty_kl: float
    loss_pct: float
    allowable_loss_pct: Optional[float] = 0.5
    is_excess: bool = False

class TransitLossRead(TransitLossBase):
    id: str
    tenant_id: str
    investigation_notes: Optional[str] = None
    created_at: datetime

    class Config:
        orm_mode = True

class TransitLossUpdate(BaseModel):
    investigation_notes: str

# ---------------------------------------------------------------------------
# List response helpers (FastAPI automatically wraps List[Schema])
# ---------------------------------------------------------------------------

# No extra code needed – the router uses `List[Schema]` directly.
