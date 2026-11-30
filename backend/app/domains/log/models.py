"""Phase 4 — Supply & Logistics domain models.

Covers the full journey of petroleum from terminal to station:
  TerminalLoading → TankerTripOrder → CustodyTransferRecord → TransitLossRecord
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.db.base import Base


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class FreightInvoiceStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    PAID = "PAID"

class TripStatus(str, enum.Enum):
    PLANNED = "PLANNED"
    DISPATCHED = "DISPATCHED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class LoadingStatus(str, enum.Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class TransferOutcome(str, enum.Enum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    PARTIAL = "PARTIAL"


# ---------------------------------------------------------------------------
# TerminalLoading
# ---------------------------------------------------------------------------

class TerminalLoading(Base):
    """Records petroleum loaded at a supply terminal into a tanker."""

    __tablename__ = "terminal_loadings"
    __table_args__ = (
        UniqueConstraint("loading_number", "tenant_id", name="uq_loading_number_tenant"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    loading_number = Column(String(50), nullable=False)
    terminal_node_id = Column(UUID(as_uuid=True), nullable=False)
    product_id = Column(UUID(as_uuid=True), nullable=False)
    # Loaded quantity in kilolitres (KL)
    loaded_qty_kl = Column(Numeric(12, 4), nullable=False)
    # Density at loading (kg/L) for mass reconciliation
    density_at_loading = Column(Numeric(8, 6), nullable=True)
    vehicle_number = Column(String(30), nullable=False)
    driver_name = Column(String(100), nullable=False)
    driver_license = Column(String(50), nullable=True)
    loading_date = Column(DateTime(timezone=True), nullable=False)
    status = Column(Enum(LoadingStatus), nullable=False, default=LoadingStatus.PENDING)
    seal_number = Column(String(50), nullable=True)
    created_by = Column(UUID(as_uuid=True), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    trip_orders = relationship("TankerTripOrder", back_populates="terminal_loading")


# ---------------------------------------------------------------------------
# Fleet Registry
# ---------------------------------------------------------------------------

class Transporter(Base):
    """S3-T1 — Transporter company registry."""
    __tablename__ = "transporters"
    __table_args__ = (
        UniqueConstraint("code", "tenant_id", name="uq_transporter_code_tenant"),
    )
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    code = Column(String(50), nullable=False)
    contact_name = Column(String(100), nullable=True)
    contact_phone = Column(String(30), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    trucks = relationship("TankTruck", back_populates="transporter")
    drivers = relationship("Driver", back_populates="transporter")


class TankTruck(Base):
    """S3-T1 — Vehicle registry."""
    __tablename__ = "tank_trucks"
    __table_args__ = (
        UniqueConstraint("registration_number", "tenant_id", name="uq_truck_reg_tenant"),
    )
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    transporter_id = Column(UUID(as_uuid=True), ForeignKey("transporters.id", ondelete="RESTRICT"), nullable=False)
    registration_number = Column(String(30), nullable=False)
    capacity_kl = Column(Numeric(10, 4), nullable=False)
    compartments = Column(Integer, nullable=False, default=1)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    transporter = relationship("Transporter", back_populates="trucks")


class Driver(Base):
    """S3-T1 — Driver registry."""
    __tablename__ = "drivers"
    __table_args__ = (
        UniqueConstraint("license_number", "tenant_id", name="uq_driver_license_tenant"),
    )
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    transporter_id = Column(UUID(as_uuid=True), ForeignKey("transporters.id", ondelete="RESTRICT"), nullable=False)
    full_name = Column(String(100), nullable=False)
    license_number = Column(String(50), nullable=False)
    license_expiry = Column(DateTime(timezone=True), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    transporter = relationship("Transporter", back_populates="drivers")


# ---------------------------------------------------------------------------
# TankerTripOrder
# ---------------------------------------------------------------------------

class TankerTripOrder(Base):
    """Dispatch order that tracks a tanker trip from terminal to destination."""

    __tablename__ = "tanker_trip_orders"
    __table_args__ = (
        UniqueConstraint("trip_number", "tenant_id", name="uq_trip_number_tenant"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    trip_number = Column(String(50), nullable=False)
    loading_id = Column(UUID(as_uuid=True), ForeignKey("terminal_loadings.id"), nullable=False)
    destination_node_id = Column(UUID(as_uuid=True), nullable=False)
    truck_id = Column(UUID(as_uuid=True), ForeignKey("tank_trucks.id", ondelete="SET NULL"), nullable=True)
    driver_id = Column(UUID(as_uuid=True), ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True)
    # Planned vs actual quantities
    planned_qty_kl = Column(Numeric(12, 4), nullable=False)
    dispatched_qty_kl = Column(Numeric(12, 4), nullable=True)
    # GPS / Route details
    origin_location = Column(String(200), nullable=True)
    destination_location = Column(String(200), nullable=True)
    estimated_arrival = Column(DateTime(timezone=True), nullable=True)
    actual_departure = Column(DateTime(timezone=True), nullable=True)
    actual_arrival = Column(DateTime(timezone=True), nullable=True)
    # Status lifecycle
    status = Column(Enum(TripStatus), nullable=False, default=TripStatus.PLANNED)
    dispatcher_id = Column(UUID(as_uuid=True), nullable=True)
    dispatch_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    terminal_loading = relationship("TerminalLoading", back_populates="trip_orders")
    custody_records = relationship("CustodyTransferRecord", back_populates="trip_order")
    proof_of_delivery = relationship("ProofOfDelivery", back_populates="trip", uselist=False)


# ---------------------------------------------------------------------------
# CustodyTransferRecord
# ---------------------------------------------------------------------------

class CustodyTransferRecord(Base):
    """Documents the handover of custody at the destination station."""

    __tablename__ = "custody_transfer_records"
    __table_args__ = (
        UniqueConstraint("transfer_number", "tenant_id", name="uq_transfer_number_tenant"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    transfer_number = Column(String(50), nullable=False)
    trip_id = Column(UUID(as_uuid=True), ForeignKey("tanker_trip_orders.id"), nullable=False)
    receiving_node_id = Column(UUID(as_uuid=True), nullable=False)
    # Dip measurements at receiving end
    received_qty_kl = Column(Numeric(12, 4), nullable=False)
    density_at_receipt = Column(Numeric(8, 6), nullable=True)
    temperature_celsius = Column(Numeric(6, 2), nullable=True)
    # Outcome
    outcome = Column(Enum(TransferOutcome), nullable=False, default=TransferOutcome.ACCEPTED)
    rejection_reason = Column(Text, nullable=True)
    received_by = Column(UUID(as_uuid=True), nullable=False)
    transfer_date = Column(DateTime(timezone=True), nullable=False)
    seal_intact = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    # Relationships
    trip_order = relationship("TankerTripOrder", back_populates="custody_records")
    transit_loss = relationship("TransitLossRecord", back_populates="custody_record", uselist=False)


# ---------------------------------------------------------------------------
# TransitLossRecord
# ---------------------------------------------------------------------------

class TransitLossRecord(Base):
    """Reconciles quantity loaded vs received; flags excess loss for investigation."""

    __tablename__ = "transit_loss_records"
    __table_args__ = (
        UniqueConstraint("custody_id", name="uq_transit_loss_custody"),
        CheckConstraint("loss_pct >= 0 AND loss_pct <= 100", name="ck_loss_pct_range"),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    custody_id = Column(UUID(as_uuid=True), ForeignKey("custody_transfer_records.id"), nullable=False)
    loaded_qty_kl = Column(Numeric(12, 4), nullable=False)
    received_qty_kl = Column(Numeric(12, 4), nullable=False)
    loss_qty_kl = Column(Numeric(12, 4), nullable=False)
    # Loss as percentage of loaded qty (computed at insert)
    loss_pct = Column(Numeric(6, 4), nullable=False)
    # Allowable loss per PESO norms (usually 0.5%)
    allowable_loss_pct = Column(Numeric(6, 4), nullable=False, default=0.5)
    is_excess = Column(Boolean, nullable=False, default=False)
    investigation_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)

    # Relationships
    custody_record = relationship("CustodyTransferRecord", back_populates="transit_loss")


# ---------------------------------------------------------------------------
# Proof of Delivery
# ---------------------------------------------------------------------------

class ProofOfDelivery(Base):
    """S3-T4 — POD required before trip close (LOG-05)."""
    __tablename__ = "proof_of_deliveries"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    trip_id = Column(UUID(as_uuid=True), ForeignKey("tanker_trip_orders.id", ondelete="RESTRICT"), nullable=False, unique=True)
    dip_reading_kl = Column(Numeric(14, 4), nullable=False)
    acknowledged_by = Column(UUID(as_uuid=True), nullable=False)
    acknowledged_at = Column(DateTime(timezone=True), nullable=False)
    seal_verified = Column(Boolean, nullable=False, default=True)
    seal_mismatch_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
    trip = relationship("TankerTripOrder", back_populates="proof_of_delivery")


# ---------------------------------------------------------------------------
# Freight Rates & Invoices
# ---------------------------------------------------------------------------

class FreightRate(Base):
    """S3-T5 — Per-transporter rate card."""
    __tablename__ = "freight_rates"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    transporter_id = Column(UUID(as_uuid=True), ForeignKey("transporters.id", ondelete="RESTRICT"), nullable=False)
    origin_node_id = Column(UUID(as_uuid=True), nullable=True)
    destination_node_id = Column(UUID(as_uuid=True), nullable=True)
    rate_per_kl = Column(Numeric(12, 4), nullable=False)
    currency = Column(String(3), nullable=False, default="INR")
    effective_from = Column(DateTime(timezone=True), nullable=False)
    effective_to = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)


class FreightInvoice(Base):
    """S3-T5 — Transporter invoice for a billing period."""
    __tablename__ = "freight_invoices"
    __table_args__ = (
        UniqueConstraint("invoice_number", "tenant_id", name="uq_freight_invoice_tenant"),
    )
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    transporter_id = Column(UUID(as_uuid=True), ForeignKey("transporters.id", ondelete="RESTRICT"), nullable=False)
    invoice_number = Column(String(50), nullable=False)
    period_from = Column(DateTime(timezone=True), nullable=False)
    period_to = Column(DateTime(timezone=True), nullable=False)
    total_kl = Column(Numeric(14, 4), nullable=False)
    amount = Column(Numeric(14, 4), nullable=False)
    currency = Column(String(3), nullable=False, default="INR")
    status = Column(Enum(FreightInvoiceStatus), nullable=False, default=FreightInvoiceStatus.PENDING)
    created_at = Column(DateTime(timezone=True), nullable=False, default=datetime.utcnow)
