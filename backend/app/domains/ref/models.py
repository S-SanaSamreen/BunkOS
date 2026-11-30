"""Refinery & Trade Domain Models (Phase 5).

Implements SRS:
  CRD §5.2 — Crude sourcing and cargo management
  REF §5.3 — Refinery operations (commercial/accounting view)
  TRD §5.4 — Trade, import/export and customs
  TRC §5.13 — Batch traceability and recall
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


# ── Enumerations ──────────────────────────────────────────────────────────────

class CargoStatus(str, enum.Enum):
    NOMINATED = "NOMINATED"
    LOADED = "LOADED"
    IN_TRANSIT = "IN_TRANSIT"
    ARRIVED = "ARRIVED"
    DISCHARGING = "DISCHARGING"
    DISCHARGED = "DISCHARGED"
    CLOSED = "CLOSED"


class RunStatus(str, enum.Enum):
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class QualityStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ON_HOLD = "ON_HOLD"


class DealType(str, enum.Enum):
    PURCHASE = "PURCHASE"
    SALE = "SALE"


class DealStatus(str, enum.Enum):
    OPEN = "OPEN"
    CONFIRMED = "CONFIRMED"
    EXECUTED = "EXECUTED"
    CANCELLED = "CANCELLED"
    DISPUTED = "DISPUTED"


class CustomsEntryType(str, enum.Enum):
    IMPORT = "IMPORT"
    EXPORT = "EXPORT"


class CustomsStatus(str, enum.Enum):
    FILED = "FILED"
    UNDER_EXAMINATION = "UNDER_EXAMINATION"
    CLEARED = "CLEARED"
    HELD = "HELD"
    REJECTED = "REJECTED"


class BlendConfidence(str, enum.Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


# ── Models ────────────────────────────────────────────────────────────────────

class CrudeCargo(Base):
    """Crude cargo record from nomination through discharge (CRD-03 to CRD-06)."""

    __tablename__ = "crude_cargoes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    cargo_number: Mapped[str] = mapped_column(String(50), nullable=False)
    crude_grade: Mapped[str] = mapped_column(String(100), nullable=False)
    vessel_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    voyage_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    load_port: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    discharge_port: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    bl_quantity_mt: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    bl_quantity_bbl: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    shore_received_mt: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    outturn_loss_mt: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    api_gravity: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 3), nullable=True)
    sulphur_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 4), nullable=True)
    laycan_start: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    laycan_end: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    discharge_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[CargoStatus] = mapped_column(Enum(CargoStatus), default=CargoStatus.NOMINATED, nullable=False, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    runs: Mapped[List["RefineryRun"]] = relationship("RefineryRun", back_populates="cargo")
    genealogy_links: Mapped[List["BatchGenealogyLink"]] = relationship("BatchGenealogyLink", back_populates="cargo")


class RefineryRun(Base):
    """Refinery processing run — commercial/accounting view only (REF-02, REF-03, REF-05)."""

    __tablename__ = "refinery_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    run_number: Mapped[str] = mapped_column(String(50), nullable=False)
    cargo_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("crude_cargoes.id", ondelete="SET NULL"), nullable=True, index=True)
    crude_grade: Mapped[str] = mapped_column(String(100), nullable=False)
    crude_charged_mt: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    run_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    run_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[RunStatus] = mapped_column(Enum(RunStatus), default=RunStatus.IN_PROGRESS, nullable=False, index=True)
    yield_petrol_mt: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    yield_diesel_mt: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    yield_atf_mt: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    yield_lpg_mt: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    yield_fuel_oil_mt: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    yield_other_mt: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    fuel_and_loss_mt: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    mass_balance_variance_mt: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    cargo: Mapped[Optional["CrudeCargo"]] = relationship("CrudeCargo", back_populates="runs")
    batches: Mapped[List["ProductBatch"]] = relationship("ProductBatch", back_populates="run")
    genealogy_links: Mapped[List["BatchGenealogyLink"]] = relationship("BatchGenealogyLink", back_populates="run")


class ProductBatch(Base):
    """Released product batch with quality gate (REF-04, REF-06, REF-09, TRC-01).

    BR-13: A batch failing specification is blocked from allocation/loading
    until an authorized disposition is recorded.
    """

    __tablename__ = "product_batches"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_number: Mapped[str] = mapped_column(String(50), nullable=False)
    run_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("refinery_runs.id", ondelete="SET NULL"), nullable=True, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity_mt: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    quantity_kl: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    density_at_15c: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 6), nullable=True)
    lab_result_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    quality_status: Mapped[QualityStatus] = mapped_column(Enum(QualityStatus), default=QualityStatus.PENDING, nullable=False, index=True)
    released_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    released_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    hold_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    production_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    run: Mapped[Optional["RefineryRun"]] = relationship("RefineryRun", back_populates="batches")
    genealogy_links: Mapped[List["BatchGenealogyLink"]] = relationship("BatchGenealogyLink", back_populates="batch")


class TradeDeal(Base):
    """Purchase or sale trade deal (TRD-01, TRD-06, TRD-08)."""

    __tablename__ = "trade_deals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    deal_number: Mapped[str] = mapped_column(String(50), nullable=False)
    deal_type: Mapped[DealType] = mapped_column(Enum(DealType), nullable=False)
    counterparty_name: Mapped[str] = mapped_column(String(200), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity_mt: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    quantity_tolerance_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 4), nullable=True)
    price_basis: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    incoterms: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    unit_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    delivery_window_start: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    delivery_window_end: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[DealStatus] = mapped_column(Enum(DealStatus), default=DealStatus.OPEN, nullable=False, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    customs_entries: Mapped[List["CustomsEntry"]] = relationship("CustomsEntry", back_populates="deal")


class CustomsEntry(Base):
    """Customs documentation and clearance milestones (TRD-03, BR-21)."""

    __tablename__ = "customs_entries"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    entry_number: Mapped[str] = mapped_column(String(50), nullable=False)
    deal_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("trade_deals.id", ondelete="CASCADE"), nullable=False, index=True)
    entry_type: Mapped[CustomsEntryType] = mapped_column(Enum(CustomsEntryType), nullable=False)
    declared_quantity_mt: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    declared_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    duty_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    port_of_entry: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    filing_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    clearance_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[CustomsStatus] = mapped_column(Enum(CustomsStatus), default=CustomsStatus.FILED, nullable=False, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    deal: Mapped["TradeDeal"] = relationship("TradeDeal", back_populates="customs_entries")


class BatchGenealogyLink(Base):
    """Batch genealogy — links a product batch to its upstream chain (TRC-01 to TRC-04).

    Forward trace: query by cargo_id/run_id to find downstream batches.
    Backward trace: query by batch_id to find upstream cargo/run/trip.
    Hold/recall: set is_on_hold=True to flag the batch and all downstream.
    """

    __tablename__ = "batch_genealogy_links"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("product_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    cargo_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("crude_cargoes.id", ondelete="SET NULL"), nullable=True, index=True)
    run_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("refinery_runs.id", ondelete="SET NULL"), nullable=True)
    loading_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    trip_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    custody_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    blend_proportion_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(7, 4), nullable=True)
    blend_confidence: Mapped[Optional[BlendConfidence]] = mapped_column(Enum(BlendConfidence), nullable=True)
    is_on_hold: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    hold_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    hold_raised_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    batch: Mapped["ProductBatch"] = relationship("ProductBatch", back_populates="genealogy_links")
    cargo: Mapped[Optional["CrudeCargo"]] = relationship("CrudeCargo", back_populates="genealogy_links")
    run: Mapped[Optional["RefineryRun"]] = relationship("RefineryRun", back_populates="genealogy_links")
