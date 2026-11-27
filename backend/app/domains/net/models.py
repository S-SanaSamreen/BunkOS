"""Distribution Network Domain Models (NET).

Implements SRS §5.9:
- Dealer, distributor and sub-dealer network structure and onboarding (NET-01, NET-02)
- Effective-dated agreements, product scope, and renewal terms (NET-03)
- Credit profiles, credit days, and exposure thresholds (NET-04)
- Bank guarantees and cash security deposits (NET-04)
- Regional territory catchment mapping (NET-06)
"""

from datetime import date, datetime
from decimal import Decimal
import enum
from typing import List, Optional
import uuid

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AgreementType(str, enum.Enum):
    DEALERSHIP = "DEALERSHIP"
    DISTRIBUTORSHIP = "DISTRIBUTORSHIP"
    SUB_DEALERSHIP = "SUB_DEALERSHIP"
    SUPPLY_CONTRACT = "SUPPLY_CONTRACT"


class AgreementStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    TERMINATED = "TERMINATED"
    EXPIRED = "EXPIRED"


class CreditProfileStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    BLOCKED_OVERDUE = "BLOCKED_OVERDUE"


class GuaranteeStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    INVOKED = "INVOKED"
    RELEASED = "RELEASED"


class PartnerAgreement(Base):
    """Effective-dated commercial contract governing partner relationships."""

    __tablename__ = "partner_agreements"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("partner_relationships.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agreement_number: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    agreement_type: Mapped[AgreementType] = mapped_column(Enum(AgreementType), nullable=False)
    status: Mapped[AgreementStatus] = mapped_column(Enum(AgreementStatus), default=AgreementStatus.DRAFT, nullable=False)
    validity_start: Mapped[date] = mapped_column(Date, nullable=False)
    validity_end: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    product_scope: Mapped[List[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), default=list, nullable=False)
    terms_and_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class CreditProfile(Base):
    """Credit and payment terms profile for a trading partner."""

    __tablename__ = "credit_profiles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    partner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("partner_relationships.id", ondelete="CASCADE"), nullable=False, index=True
    )
    credit_limit: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0.0000"), nullable=False)
    credit_days: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    temporary_enhancement_limit: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    enhancement_expiry: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_blocked_overdue: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[CreditProfileStatus] = mapped_column(
        Enum(CreditProfileStatus), default=CreditProfileStatus.ACTIVE, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class BankGuarantee(Base):
    """Bank guarantee securing petroleum trade credit."""

    __tablename__ = "bank_guarantees"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    partner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("partner_relationships.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bg_number: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    issuing_bank: Mapped[str] = mapped_column(String(255), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    claim_period_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    status: Mapped[GuaranteeStatus] = mapped_column(
        Enum(GuaranteeStatus), default=GuaranteeStatus.ACTIVE, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class SecurityDeposit(Base):
    """Cash or fixed deposit held as credit security."""

    __tablename__ = "security_deposits"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    partner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("partner_relationships.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reference_number: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    deposit_date: Mapped[date] = mapped_column(Date, nullable=False)
    interest_bearing: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    interest_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 4), nullable=True)
    status: Mapped[GuaranteeStatus] = mapped_column(
        Enum(GuaranteeStatus), default=GuaranteeStatus.ACTIVE, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class TerritoryOutletMapping(Base):
    """Territory mapping linking regional zones to operational retail and depot nodes."""

    __tablename__ = "territory_outlet_mappings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    region_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("regions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    node_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
