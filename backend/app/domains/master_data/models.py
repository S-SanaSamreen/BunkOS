"""Master Data and Unit of Measure (UoM) models.

Implements SRS §5.15 (PLT-03, PLT-08), §7 (BR-12), and §8:
- Product and product grade masters
- Units of measure (L, KL, BBL, M3, KG, MT)
- Conversion rules preserving original quantity, standard quantity, and conversion factor.
"""

from decimal import Decimal
import enum
import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ProductCategory(str, enum.Enum):
    MOTOR_SPIRIT = "MOTOR_SPIRIT"  # Petrol
    HIGH_SPEED_DIESEL = "HIGH_SPEED_DIESEL"  # Diesel
    CRUDE_OIL = "CRUDE_OIL"
    ATF = "ATF"  # Aviation Turbine Fuel
    LPG = "LPG"
    LUBRICANT = "LUBRICANT"
    BIOFUEL = "BIOFUEL"


class UoMDimension(str, enum.Enum):
    VOLUME = "VOLUME"
    MASS = "MASS"


class UnitOfMeasure(Base):
    """System-wide UoM master table."""

    __tablename__ = "units_of_measure"

    code: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    dimension: Mapped[UoMDimension] = mapped_column(Enum(UoMDimension), nullable=False)
    is_base_unit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Factor to base unit: Base for VOLUME is LITRE (L=1.0). Base for MASS is KILOGRAM (KG=1.0).
    factor_to_base: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class Product(Base):
    """Product master table."""

    __tablename__ = "products"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[ProductCategory] = mapped_column(Enum(ProductCategory), nullable=False)
    default_uom_code: Mapped[str] = mapped_column(String(20), ForeignKey("units_of_measure.code"), nullable=False)
    standard_uom_code: Mapped[str] = mapped_column(String(20), ForeignKey("units_of_measure.code"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class ProductGrade(Base):
    """Product grade with specification and reference density."""

    __tablename__ = "product_grades"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    specification: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)  # e.g., "BS-VI", "Euro-6"
    # Reference density in kg/L at reference condition (e.g. 15°C per standard)
    reference_density_kg_per_l: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    reference_temp_celsius: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("15.0"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
