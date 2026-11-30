"""Pydantic schemas for Terminal Management (TRM) domain."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import List, Optional
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.domains.trm.models import (
    GantryStatus, LedgerEntryType, PermitStatus, PermitType, ReceiptMode,
)


# ── Terminal Tank ─────────────────────────────────────────────────────────────

class TerminalTankCreate(BaseModel):
    node_id: uuid.UUID
    product_id: uuid.UUID
    tank_code: str = Field(..., max_length=50)
    label: str = Field(..., max_length=100)
    capacity_kl: Decimal
    dead_stock_kl: Decimal = Decimal("0")
    safe_fill_kl: Optional[Decimal] = None


class TerminalTankResponse(TerminalTankCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    current_stock_kl: Decimal
    last_dip_kl: Optional[Decimal] = None
    last_dip_at: Optional[datetime] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Terminal Receipt ──────────────────────────────────────────────────────────

class TerminalReceiptCreate(BaseModel):
    tank_id: uuid.UUID
    receipt_number: str = Field(..., max_length=50)
    receipt_mode: ReceiptMode
    quantity_kl: Decimal
    density_kg_l: Optional[Decimal] = None
    temperature_c: Optional[Decimal] = None
    quality_passed: bool = True
    quality_notes: Optional[str] = None
    received_at: datetime
    received_by: uuid.UUID


class TerminalReceiptResponse(TerminalReceiptCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Gantry Loading Order ──────────────────────────────────────────────────────

class GantryOrderCreate(BaseModel):
    tank_id: uuid.UUID
    order_number: str = Field(..., max_length=50)
    vehicle_number: str = Field(..., max_length=30)
    driver_name: str = Field(..., max_length=100)
    driver_license: Optional[str] = None
    seal_numbers: Optional[str] = None
    authorised_qty_kl: Decimal


class GantryAuthoriseRequest(BaseModel):
    pre_checks_passed: bool


class GantryLoadRequest(BaseModel):
    loaded_qty_kl: Decimal
    density_kg_l: Optional[Decimal] = None
    temperature_c: Optional[Decimal] = None
    seal_numbers: Optional[str] = None


class GantryOrderResponse(GantryOrderCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    loaded_qty_kl: Optional[Decimal] = None
    density_kg_l: Optional[Decimal] = None
    temperature_c: Optional[Decimal] = None
    pre_checks_passed: bool
    status: GantryStatus
    authorised_by: Optional[uuid.UUID] = None
    authorised_at: Optional[datetime] = None
    loaded_at: Optional[datetime] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Weighbridge ───────────────────────────────────────────────────────────────

class WeighbridgeCreate(BaseModel):
    loading_order_id: uuid.UUID
    gross_weight_kg: Decimal
    tare_weight_kg: Decimal
    density_kg_l: Optional[Decimal] = None
    weighed_at: datetime
    weighed_by: uuid.UUID


class WeighbridgeResponse(WeighbridgeCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    net_weight_kg: Decimal
    volume_kl: Optional[Decimal] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Stock Ledger ──────────────────────────────────────────────────────────────

class LedgerAdjustmentCreate(BaseModel):
    tank_id: uuid.UUID
    quantity_kl: Decimal          # positive=in, negative=out
    notes: Optional[str] = None
    entry_at: datetime


class StockLedgerResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    tank_id: uuid.UUID
    entry_type: LedgerEntryType
    reference_id: Optional[uuid.UUID] = None
    quantity_kl: Decimal
    balance_kl: Decimal
    notes: Optional[str] = None
    entry_at: datetime
    created_by: uuid.UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Permit to Work ────────────────────────────────────────────────────────────

class PermitCreate(BaseModel):
    node_id: uuid.UUID
    permit_number: str = Field(..., max_length=50)
    work_description: str
    permit_type: PermitType
    valid_from: datetime
    valid_until: datetime


class PermitResponse(PermitCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    status: PermitStatus
    issued_by: uuid.UUID
    closed_at: Optional[datetime] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
