"""Pydantic v2 schemas for Indents and Allocation (IND)."""
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field
from app.domains.ind.models import IndentStatus, AlertSeverity


class IndentItemCreate(BaseModel):
    product_id: uuid.UUID
    requested_quantity_litres: Decimal
    unit_price: Decimal = Decimal("0.0000")
    tax_amount: Decimal = Decimal("0.0000")


class IndentItemResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    requested_quantity_litres: Decimal
    allocated_quantity_litres: Decimal
    unit_price: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    model_config = ConfigDict(from_attributes=True)


class IndentCreate(BaseModel):
    source_node_id: uuid.UUID
    destination_node_id: uuid.UUID
    requested_delivery_date: date
    partner_id: Optional[uuid.UUID] = None
    items: List[IndentItemCreate]


class IndentTransitionRequest(BaseModel):
    target_status: IndentStatus
    cancellation_reason: Optional[str] = None


class IndentResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    indent_number: str
    source_node_id: uuid.UUID
    destination_node_id: uuid.UUID
    partner_id: Optional[uuid.UUID] = None
    status: IndentStatus
    requested_delivery_date: date
    total_volume_litres: Decimal
    estimated_amount: Decimal
    cancellation_reason: Optional[str] = None
    items: List[IndentItemResponse] = []
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class AllocationQuotaCreate(BaseModel):
    node_id: uuid.UUID
    product_id: uuid.UUID
    quantity_litres: Decimal
    period_month: int
    period_year: int


class AllocationQuotaResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    node_id: uuid.UUID
    product_id: uuid.UUID
    period_month: int
    period_year: int
    allocated_quota_litres: Decimal
    utilized_quota_litres: Decimal
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class DryOutAlertCheckRequest(BaseModel):
    node_id: uuid.UUID
    tank_id: uuid.UUID
    product_id: uuid.UUID
    current_stock_litres: Decimal
    daily_run_rate_litres: Decimal


class DryOutAlertResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    node_id: uuid.UUID
    tank_id: uuid.UUID
    product_id: uuid.UUID
    current_stock_litres: Decimal
    daily_run_rate_litres: Decimal
    projected_hours_to_dry_out: Decimal
    severity: AlertSeverity
    is_resolved: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
