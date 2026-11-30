"""Pydantic v2 schemas for Refinery & Trade domain (Phase 5)."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.domains.ref.models import (
    BlendConfidence,
    CargoStatus,
    CustomsEntryType,
    CustomsStatus,
    DealStatus,
    DealType,
    QualityStatus,
    RunStatus,
)


# ── Crude Cargo ───────────────────────────────────────────────────────────────

class CrudeCargoCreate(BaseModel):
    cargo_number: str = Field(..., max_length=50)
    crude_grade: str = Field(..., max_length=100)
    vessel_name: Optional[str] = None
    voyage_number: Optional[str] = None
    load_port: Optional[str] = None
    discharge_port: Optional[str] = None
    bl_quantity_mt: Optional[Decimal] = None
    bl_quantity_bbl: Optional[Decimal] = None
    api_gravity: Optional[Decimal] = None
    sulphur_pct: Optional[Decimal] = None
    laycan_start: Optional[date] = None
    laycan_end: Optional[date] = None
    notes: Optional[str] = None


class CrudeCargoStatusUpdate(BaseModel):
    status: CargoStatus
    shore_received_mt: Optional[Decimal] = None
    discharge_date: Optional[date] = None


class CrudeCargoResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    cargo_number: str
    crude_grade: str
    vessel_name: Optional[str] = None
    voyage_number: Optional[str] = None
    load_port: Optional[str] = None
    discharge_port: Optional[str] = None
    bl_quantity_mt: Optional[Decimal] = None
    bl_quantity_bbl: Optional[Decimal] = None
    shore_received_mt: Optional[Decimal] = None
    outturn_loss_mt: Optional[Decimal] = None
    api_gravity: Optional[Decimal] = None
    sulphur_pct: Optional[Decimal] = None
    laycan_start: Optional[date] = None
    laycan_end: Optional[date] = None
    discharge_date: Optional[date] = None
    status: CargoStatus
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Refinery Run ──────────────────────────────────────────────────────────────

class RefineryRunCreate(BaseModel):
    run_number: str = Field(..., max_length=50)
    cargo_id: Optional[uuid.UUID] = None
    crude_grade: str = Field(..., max_length=100)
    crude_charged_mt: Decimal
    run_start: datetime
    notes: Optional[str] = None


class RefineryRunComplete(BaseModel):
    run_end: datetime
    yield_petrol_mt: Optional[Decimal] = None
    yield_diesel_mt: Optional[Decimal] = None
    yield_atf_mt: Optional[Decimal] = None
    yield_lpg_mt: Optional[Decimal] = None
    yield_fuel_oil_mt: Optional[Decimal] = None
    yield_other_mt: Optional[Decimal] = None
    fuel_and_loss_mt: Optional[Decimal] = None
    notes: Optional[str] = None


class RefineryRunResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    run_number: str
    cargo_id: Optional[uuid.UUID] = None
    crude_grade: str
    crude_charged_mt: Decimal
    run_start: datetime
    run_end: Optional[datetime] = None
    status: RunStatus
    yield_petrol_mt: Optional[Decimal] = None
    yield_diesel_mt: Optional[Decimal] = None
    yield_atf_mt: Optional[Decimal] = None
    yield_lpg_mt: Optional[Decimal] = None
    yield_fuel_oil_mt: Optional[Decimal] = None
    yield_other_mt: Optional[Decimal] = None
    fuel_and_loss_mt: Optional[Decimal] = None
    mass_balance_variance_mt: Optional[Decimal] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Product Batch ─────────────────────────────────────────────────────────────

class ProductBatchCreate(BaseModel):
    batch_number: str = Field(..., max_length=50)
    run_id: Optional[uuid.UUID] = None
    product_id: uuid.UUID
    quantity_mt: Decimal
    quantity_kl: Optional[Decimal] = None
    density_at_15c: Optional[Decimal] = None
    lab_result_summary: Optional[str] = None
    production_date: date


class BatchQualityDecision(BaseModel):
    quality_status: QualityStatus
    lab_result_summary: Optional[str] = None
    hold_reason: Optional[str] = None


class ProductBatchResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    batch_number: str
    run_id: Optional[uuid.UUID] = None
    product_id: uuid.UUID
    quantity_mt: Decimal
    quantity_kl: Optional[Decimal] = None
    density_at_15c: Optional[Decimal] = None
    lab_result_summary: Optional[str] = None
    quality_status: QualityStatus
    released_by: Optional[uuid.UUID] = None
    released_at: Optional[datetime] = None
    hold_reason: Optional[str] = None
    production_date: date
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Trade Deal ────────────────────────────────────────────────────────────────

class TradeDealCreate(BaseModel):
    deal_number: str = Field(..., max_length=50)
    deal_type: DealType
    counterparty_name: str = Field(..., max_length=200)
    product_id: uuid.UUID
    quantity_mt: Decimal
    quantity_tolerance_pct: Optional[Decimal] = None
    price_basis: Optional[str] = None
    incoterms: Optional[str] = None
    currency: str = Field(default="USD", max_length=10)
    unit_price: Optional[Decimal] = None
    delivery_window_start: Optional[date] = None
    delivery_window_end: Optional[date] = None
    notes: Optional[str] = None


class TradeDealResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    deal_number: str
    deal_type: DealType
    counterparty_name: str
    product_id: uuid.UUID
    quantity_mt: Decimal
    quantity_tolerance_pct: Optional[Decimal] = None
    price_basis: Optional[str] = None
    incoterms: Optional[str] = None
    currency: str
    unit_price: Optional[Decimal] = None
    delivery_window_start: Optional[date] = None
    delivery_window_end: Optional[date] = None
    status: DealStatus
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Customs Entry ─────────────────────────────────────────────────────────────

class CustomsEntryCreate(BaseModel):
    entry_number: str = Field(..., max_length=50)
    deal_id: uuid.UUID
    entry_type: CustomsEntryType
    declared_quantity_mt: Decimal
    declared_value: Optional[Decimal] = None
    currency: str = Field(default="USD", max_length=10)
    duty_amount: Optional[Decimal] = None
    port_of_entry: Optional[str] = None
    filing_date: Optional[date] = None
    notes: Optional[str] = None


class CustomsStatusUpdate(BaseModel):
    status: CustomsStatus
    clearance_date: Optional[date] = None
    notes: Optional[str] = None


class CustomsEntryResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    entry_number: str
    deal_id: uuid.UUID
    entry_type: CustomsEntryType
    declared_quantity_mt: Decimal
    declared_value: Optional[Decimal] = None
    currency: str
    duty_amount: Optional[Decimal] = None
    port_of_entry: Optional[str] = None
    filing_date: Optional[date] = None
    clearance_date: Optional[date] = None
    status: CustomsStatus
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Batch Genealogy ───────────────────────────────────────────────────────────

class BatchGenealogyLinkCreate(BaseModel):
    batch_id: uuid.UUID
    cargo_id: Optional[uuid.UUID] = None
    run_id: Optional[uuid.UUID] = None
    loading_id: Optional[uuid.UUID] = None
    trip_id: Optional[uuid.UUID] = None
    custody_id: Optional[uuid.UUID] = None
    blend_proportion_pct: Optional[Decimal] = None
    blend_confidence: Optional[BlendConfidence] = None


class BatchHoldRequest(BaseModel):
    hold_reason: str


class BatchGenealogyLinkResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    batch_id: uuid.UUID
    cargo_id: Optional[uuid.UUID] = None
    run_id: Optional[uuid.UUID] = None
    loading_id: Optional[uuid.UUID] = None
    trip_id: Optional[uuid.UUID] = None
    custody_id: Optional[uuid.UUID] = None
    blend_proportion_pct: Optional[Decimal] = None
    blend_confidence: Optional[BlendConfidence] = None
    is_on_hold: bool
    hold_reason: Optional[str] = None
    hold_raised_at: Optional[datetime] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
