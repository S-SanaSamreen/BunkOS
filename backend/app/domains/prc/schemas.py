"""Pydantic v2 schemas for Pricing and Taxation (PRC)."""
from datetime import date, datetime
from decimal import Decimal
from typing import Dict, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field
from app.domains.prc.models import TaxType, TaxRateType, PriceRevisionStatus


class PriceBuildUpCreate(BaseModel):
    product_id: uuid.UUID
    location_node_id: uuid.UUID
    base_rate: Decimal
    freight_rate: Decimal = Decimal("0.0000")
    dealer_margin: Decimal = Decimal("0.0000")
    effective_from: Optional[datetime] = None


class PriceBuildUpResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    product_id: uuid.UUID
    location_node_id: uuid.UUID
    base_rate_per_litre: Decimal
    freight_rate_per_litre: Decimal
    dealer_margin_per_litre: Decimal
    effective_from: datetime
    effective_to: Optional[datetime] = None
    status: PriceRevisionStatus
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TaxRuleCreate(BaseModel):
    jurisdiction_code: str = Field(..., max_length=20)
    product_id: uuid.UUID
    tax_type: TaxType
    rate_type: TaxRateType
    rate_value: Decimal
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None


class TaxRuleResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    jurisdiction_code: str
    product_id: uuid.UUID
    tax_type: TaxType
    rate_type: TaxRateType
    rate_value: Decimal
    effective_from: datetime
    effective_to: Optional[datetime] = None
    is_active: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class MarginScheduleCreate(BaseModel):
    product_id: uuid.UUID
    slab_min_kl: Decimal
    slab_max_kl: Optional[Decimal] = None
    margin_rate_per_litre: Decimal
    effective_from: date = Field(default_factory=date.today)
    effective_to: Optional[date] = None


class MarginScheduleResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    product_id: uuid.UUID
    slab_min_kl: Decimal
    slab_max_kl: Optional[Decimal] = None
    margin_rate_per_litre: Decimal
    effective_from: date
    effective_to: Optional[date] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class PriceCalculationRequest(BaseModel):
    product_id: uuid.UUID
    location_node_id: uuid.UUID
    jurisdiction_code: str
    quantity_litres: Decimal


class PriceCalculationResponse(BaseModel):
    unit_base_rate: Decimal
    unit_gross_price: Decimal
    base_total: Decimal
    tax_total: Decimal
    gross_total: Decimal
    taxes: Dict[str, Decimal]
