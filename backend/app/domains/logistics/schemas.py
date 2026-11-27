"""Pydantic schemas for Logistics domain (Phase 4)."""

from __future__ import annotations

from typing import Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field

# --- Terminal ---
class TerminalCreate(BaseModel):
    name: str = Field(..., max_length=100)
    location: Optional[str] = None
    capacity_litres: float = Field(..., gt=0)

class TerminalResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    location: Optional[str]
    capacity_litres: float
    current_stock_litres: float
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True

# --- Vehicle ---
class VehicleCreate(BaseModel):
    registration_no: str = Field(..., max_length=50)
    type: str = Field(..., max_length=50)
    capacity_litres: float = Field(..., gt=0)

class VehicleResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    registration_no: str
    type: str
    capacity_litres: float
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True

# --- Trip ---
class TripCreate(BaseModel):
    vehicle_id: Optional[UUID] = None
    origin_node_id: Optional[UUID] = None
    destination_node_id: Optional[UUID] = None
    scheduled_start: datetime
    scheduled_end: datetime

class TripResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    vehicle_id: Optional[UUID]
    origin_node_id: Optional[UUID]
    destination_node_id: Optional[UUID]
    scheduled_start: datetime
    scheduled_end: datetime
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True

# --- Seal ---
class SealCreate(BaseModel):
    trip_id: UUID
    seal_code: str = Field(..., max_length=100)

class SealResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    trip_id: UUID
    seal_code: str
    issued_at: datetime
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True

# --- DeliveryProof ---
class DeliveryProofCreate(BaseModel):
    trip_id: UUID
    photo_path: str = Field(..., max_length=255)

class DeliveryProofResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    trip_id: UUID
    photo_path: str
    timestamp: datetime
    verified_by: Optional[UUID] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True

# --- TransitLoss ---
class TransitLossCreate(BaseModel):
    trip_id: UUID
    loss_litres: float = Field(..., ge=0)
    reason: Optional[str] = None

class TransitLossResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    trip_id: UUID
    loss_litres: float
    reason: Optional[str]
    recorded_at: datetime
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True
