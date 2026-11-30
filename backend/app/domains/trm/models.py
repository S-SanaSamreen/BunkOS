"""Terminal Management domain models (TRM-01 to TRM-09)."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, Enum, ForeignKey,
    Numeric, String, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class GantryStatus(str, enum.Enum):
    PENDING = "PENDING"
    AUTHORISED = "AUTHORISED"
    LOADED = "LOADED"
    CANCELLED = "CANCELLED"


class ReceiptMode(str, enum.Enum):
    PIPELINE = "PIPELINE"
    SHIP = "SHIP"
    RAIL = "RAIL"
    ROAD = "ROAD"


class LedgerEntryType(str, enum.Enum):
    RECEIPT = "RECEIPT"
    DISPATCH = "DISPATCH"
    ADJUSTMENT = "ADJUSTMENT"
    DIP = "DIP"


class PermitType(str, enum.Enum):
    HOT_WORK = "HOT_WORK"
    CONFINED_SPACE = "CONFINED_SPACE"
    ELECTRICAL = "ELECTRICAL"
    GENERAL = "GENERAL"


class PermitStatus(str, enum.Enum):
    OPEN = "OPEN"
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"


class TerminalTank(Base):
    """TRM-01 — Tank farm master with capacity, dead stock and live stock."""

    __tablename__ = "terminal_tanks"
    __table_args__ = (
        UniqueConstraint("tank_code", "tenant_id", name="uq_tank_code_tenant"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    node_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("products.id", ondelete="RESTRICT"), nullable=False)
    tank_code: Mapped[str] = mapped_column(String(50), nullable=False)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    capacity_kl: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    dead_stock_kl: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False, default=Decimal("0"))
    safe_fill_kl: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    current_stock_kl: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False, default=Decimal("0"))
    last_dip_kl: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    last_dip_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    receipts: Mapped[List["TerminalReceipt"]] = relationship("TerminalReceipt", back_populates="tank")
    loading_orders: Mapped[List["GantryLoadingOrder"]] = relationship("GantryLoadingOrder", back_populates="tank")
    ledger_entries: Mapped[List["TerminalStockLedger"]] = relationship("TerminalStockLedger", back_populates="tank")


class TerminalReceipt(Base):
    """TRM-02 — Pipeline, ship, rail and road receipts with quality check."""

    __tablename__ = "terminal_receipts"
    __table_args__ = (
        UniqueConstraint("receipt_number", "tenant_id", name="uq_receipt_number_tenant"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    tank_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("terminal_tanks.id", ondelete="RESTRICT"), nullable=False)
    receipt_number: Mapped[str] = mapped_column(String(50), nullable=False)
    receipt_mode: Mapped[ReceiptMode] = mapped_column(Enum(ReceiptMode), nullable=False)
    quantity_kl: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    density_kg_l: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 6), nullable=True)
    temperature_c: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)
    quality_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    quality_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    tank: Mapped["TerminalTank"] = relationship("TerminalTank", back_populates="receipts")


class GantryLoadingOrder(Base):
    """TRM-03 — Bay scheduling, pre-loading checks and loading authorisation."""

    __tablename__ = "gantry_loading_orders"
    __table_args__ = (
        UniqueConstraint("order_number", "tenant_id", name="uq_gantry_order_tenant"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    tank_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("terminal_tanks.id", ondelete="RESTRICT"), nullable=False)
    order_number: Mapped[str] = mapped_column(String(50), nullable=False)
    vehicle_number: Mapped[str] = mapped_column(String(30), nullable=False)
    driver_name: Mapped[str] = mapped_column(String(100), nullable=False)
    driver_license: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    seal_numbers: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    authorised_qty_kl: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    loaded_qty_kl: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    density_kg_l: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 6), nullable=True)
    temperature_c: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 2), nullable=True)
    pre_checks_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[GantryStatus] = mapped_column(Enum(GantryStatus), nullable=False, default=GantryStatus.PENDING)
    authorised_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    authorised_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    loaded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    tank: Mapped["TerminalTank"] = relationship("TerminalTank", back_populates="loading_orders")
    weighbridge_record: Mapped[Optional["WeighbridgeRecord"]] = relationship("WeighbridgeRecord", back_populates="loading_order", uselist=False)


class WeighbridgeRecord(Base):
    """TRM-04 — Gross, tare and net weights with density-based volume reconciliation."""

    __tablename__ = "weighbridge_records"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    loading_order_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("gantry_loading_orders.id", ondelete="RESTRICT"), nullable=False, unique=True)
    gross_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tare_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    net_weight_kg: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    density_kg_l: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 6), nullable=True)
    volume_kl: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 4), nullable=True)
    weighed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    weighed_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    loading_order: Mapped["GantryLoadingOrder"] = relationship("GantryLoadingOrder", back_populates="weighbridge_record")


class TerminalStockLedger(Base):
    """TRM-05 — Per-tank stock ledger: opening + receipts - dispatches = closing."""

    __tablename__ = "terminal_stock_ledger"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    tank_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("terminal_tanks.id", ondelete="RESTRICT"), nullable=False)
    entry_type: Mapped[LedgerEntryType] = mapped_column(Enum(LedgerEntryType), nullable=False)
    reference_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    quantity_kl: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)  # positive=in, negative=out
    balance_kl: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    entry_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    tank: Mapped["TerminalTank"] = relationship("TerminalTank", back_populates="ledger_entries")


class PermitToWork(Base):
    """TRM-09 — Safety permits to work (hot work, confined space, etc.)."""

    __tablename__ = "permits_to_work"
    __table_args__ = (
        UniqueConstraint("permit_number", "tenant_id", name="uq_permit_number_tenant"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    node_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False)
    permit_number: Mapped[str] = mapped_column(String(50), nullable=False)
    work_description: Mapped[str] = mapped_column(Text, nullable=False)
    permit_type: Mapped[PermitType] = mapped_column(Enum(PermitType), nullable=False)
    status: Mapped[PermitStatus] = mapped_column(Enum(PermitStatus), nullable=False, default=PermitStatus.OPEN)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    issued_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
