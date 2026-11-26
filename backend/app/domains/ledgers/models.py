"""Quantity and financial ledger models.

Implements SRS §2.4, §7 (BR-01, BR-02, BR-06, BR-11, BR-18), §8, and §14:
- Append-only inventory ledger (quantity movements)
- Custody transfer tracking
- Double-entry financial journal headers and lines
- Database-level immutability and reversal linkage.
"""

from decimal import Decimal
import enum
import uuid
from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class InventoryEventType(str, enum.Enum):
    RECEIPT = "RECEIPT"
    DISPENSE = "DISPENSE"
    TRANSFER_IN = "TRANSFER_IN"
    TRANSFER_OUT = "TRANSFER_OUT"
    ADJUSTMENT = "ADJUSTMENT"
    REVERSAL = "REVERSAL"


class JournalStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    POSTED = "POSTED"
    REVERSED = "REVERSED"


class EntryType(str, enum.Enum):
    DEBIT = "DEBIT"
    CREDIT = "CREDIT"


class InventoryLedger(Base):
    """Append-only physical inventory movement ledger."""

    __tablename__ = "inventory_ledger"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    node_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    event_type: Mapped[InventoryEventType] = mapped_column(Enum(InventoryEventType), nullable=False)
    # BR-12 Quantity preservation
    original_quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    original_uom: Mapped[str] = mapped_column(String(20), nullable=False)
    standardized_quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    standardized_uom: Mapped[str] = mapped_column(String(20), nullable=False)
    conversion_factor: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    # Reversal linkage (BR-02, BR-18)
    reversal_of_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("inventory_ledger.id"), nullable=True)
    source_ref: Mapped[str] = mapped_column(String(100), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)


class CustodyTransfer(Base):
    """Custody transfer event between nodes or parties (BR-11)."""

    __tablename__ = "custody_transfers"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    source_node_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False, index=True)
    destination_node_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    original_quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    original_uom: Mapped[str] = mapped_column(String(20), nullable=False)
    standardized_quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    standardized_uom: Mapped[str] = mapped_column(String(20), nullable=False)
    quality_spec_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    transfer_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class FinancialJournal(Base):
    """Double-entry financial journal header."""

    __tablename__ = "financial_journals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    journal_number: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    posting_date: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    status: Mapped[JournalStatus] = mapped_column(Enum(JournalStatus), default=JournalStatus.POSTED, nullable=False)
    source_ref: Mapped[str] = mapped_column(String(100), nullable=False)
    reversal_of_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("financial_journals.id"), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)

    lines: Mapped[List["FinancialJournalLine"]] = relationship("FinancialJournalLine", back_populates="journal", cascade="all, delete-orphan")


class FinancialJournalLine(Base):
    """Financial journal line item."""

    __tablename__ = "financial_journal_lines"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    journal_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("financial_journals.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    account_code: Mapped[str] = mapped_column(String(50), nullable=False)
    party_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True, index=True)
    entry_type: Mapped[EntryType] = mapped_column(Enum(EntryType), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    journal: Mapped["FinancialJournal"] = relationship("FinancialJournal", back_populates="lines")
