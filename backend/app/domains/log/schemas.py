"""Pydantic schemas for the Supply & Logistics (Phase 4) domain.

These schemas are used by the FastAPI router (`app/domains/log/router.py`) for request
validation and response models. They mirror the SQLAlchemy models defined in
`app/domains/log/models.py`.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.domains.log.models import LoadingStatus, TripStatus, TransferOutcome, FreightInvoiceStatus

# ---------------------------------------------------------------------------
# Fleet Registry schemas
# ---------------------------------------------------------------------------

class TransporterCreate(BaseModel):
    name: str = Field(..., max_length=255)
    code: str = Field(..., max_length=50)
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None

class TransporterRead(TransporterCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    is_active: bool
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class TankTruckCreate(BaseModel):
    transporter_id: uuid.UUID
    registration_number: str = Field(..., max_length=30)
    capacity_kl: float
    compartments: int = 1

class TankTruckRead(TankTruckCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    is_active: bool
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class DriverCreate(BaseModel):
    transporter_id: uuid.UUID
    full_name: str = Field(..., max_length=100)
    license_number: str = Field(..., max_length=50)
    license_expiry: Optional[datetime] = None

class DriverRead(DriverCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    is_active: bool
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Trip assignment
# ---------------------------------------------------------------------------

class TripAssignFleet(BaseModel):
    truck_id: uuid.UUID
    driver_id: uuid.UUID


# ---------------------------------------------------------------------------
# Proof of Delivery
# ---------------------------------------------------------------------------

class ProofOfDeliveryCreate(BaseModel):
    trip_id: uuid.UUID
    dip_reading_kl: float
    acknowledged_by: uuid.UUID
    acknowledged_at: datetime
    seal_verified: bool = True
    seal_mismatch_notes: Optional[str] = None

class ProofOfDeliveryRead(ProofOfDeliveryCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Freight
# ---------------------------------------------------------------------------

class FreightRateCreate(BaseModel):
    transporter_id: uuid.UUID
    origin_node_id: Optional[uuid.UUID] = None
    destination_node_id: Optional[uuid.UUID] = None
    rate_per_kl: float
    currency: str = "INR"
    effective_from: datetime
    effective_to: Optional[datetime] = None

class FreightRateRead(FreightRateCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)


class FreightInvoiceCreate(BaseModel):
    transporter_id: uuid.UUID
    invoice_number: str = Field(..., max_length=50)
    period_from: datetime
    period_to: datetime
    total_kl: float
    amount: float
    currency: str = "INR"

class FreightInvoiceRead(FreightInvoiceCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    status: FreightInvoiceStatus
    created_at: Optional[datetime] = None
    model_config = ConfigDict(from_attributes=True)

# ---------------------------------------------------------------------------
# Terminal Loading schemas
# ---------------------------------------------------------------------------

class TerminalLoadingBase(BaseModel):
    loading_number: str = Field(..., max_length=50)
    terminal_node_id: uuid.UUID
    product_id: uuid.UUID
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
    id: uuid.UUID
    tenant_id: uuid.UUID
    status: LoadingStatus
    created_by: uuid.UUID
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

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
    loading_id: uuid.UUID
    destination_node_id: uuid.UUID
    planned_qty_kl: float
    origin_location: Optional[str] = None
    destination_location: Optional[str] = None
    estimated_arrival: Optional[datetime] = None

class TripOrderCreate(TripOrderBase):
    pass

class TripOrderRead(TripOrderBase):
    id: uuid.UUID
    tenant_id: uuid.UUID
    truck_id: Optional[uuid.UUID] = None
    driver_id: Optional[uuid.UUID] = None
    dispatched_qty_kl: Optional[float] = None
    actual_departure: Optional[datetime] = None
    actual_arrival: Optional[datetime] = None
    status: TripStatus
    dispatcher_id: Optional[uuid.UUID] = None
    dispatch_notes: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

# ---------------------------------------------------------------------------
# Trip dispatch payload
# ---------------------------------------------------------------------------

class TripDispatchUpdate(BaseModel):
    dispatched_qty_kl: Optional[float] = None
    actual_departure: Optional[datetime] = None
    dispatch_notes: Optional[str] = None
    dispatcher_id: Optional[uuid.UUID] = None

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
    trip_id: uuid.UUID
    receiving_node_id: uuid.UUID
    received_qty_kl: float
    density_at_receipt: Optional[float] = None
    temperature_celsius: Optional[float] = None
    outcome: TransferOutcome = TransferOutcome.ACCEPTED
    rejection_reason: Optional[str] = None
    received_by: uuid.UUID
    transfer_date: datetime
    seal_intact: bool = True

class CustodyTransferCreate(CustodyTransferBase):
    pass

class CustodyTransferRead(CustodyTransferBase):
    id: uuid.UUID
    tenant_id: uuid.UUID
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

# ---------------------------------------------------------------------------
# Transit Loss schemas
# ---------------------------------------------------------------------------

class TransitLossBase(BaseModel):
    custody_id: uuid.UUID
    loaded_qty_kl: float
    received_qty_kl: float
    loss_qty_kl: float
    loss_pct: float
    allowable_loss_pct: Optional[float] = 0.5
    is_excess: bool = False

class TransitLossRead(TransitLossBase):
    id: uuid.UUID
    tenant_id: uuid.UUID
    investigation_notes: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class TransitLossUpdate(BaseModel):
    investigation_notes: str
