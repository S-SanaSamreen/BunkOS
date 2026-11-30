"""Pydantic v2 schemas for the station domain."""
import uuid
from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field
from app.domains.station.models import (
    DispenserStatus, NozzleStatus, TankStatus, ShiftStatus,
    ReadingType, FuelReceiptStatus, MaintenanceType, MaintenanceStatus,
    StationAuditStatus, AuditFindingCategory,
)


# ── Dispenser ────────────────────────────────────────────────────────────────

class DispenserCreate(BaseModel):
    code: str = Field(..., max_length=50)
    label: str = Field(..., max_length=100)
    status: DispenserStatus = DispenserStatus.ACTIVE


class DispenserResponse(DispenserCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    node_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Nozzle ───────────────────────────────────────────────────────────────────

class NozzleCreate(BaseModel):
    code: str = Field(..., max_length=50)
    label: str = Field(..., max_length=100)
    product_id: uuid.UUID
    status: NozzleStatus = NozzleStatus.ACTIVE
    meter_rollover_limit: Decimal = Field(default=Decimal("99999.9999"))


class NozzleResponse(NozzleCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    dispenser_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── StorageTank ──────────────────────────────────────────────────────────────

class StorageTankCreate(BaseModel):
    code: str = Field(..., max_length=50)
    label: str = Field(..., max_length=100)
    product_id: uuid.UUID
    capacity_litres: Decimal
    status: TankStatus = TankStatus.ACTIVE


class StorageTankResponse(StorageTankCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    node_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── StationPrice ─────────────────────────────────────────────────────────────

class StationPriceCreate(BaseModel):
    product_id: uuid.UUID
    grade_id: Optional[uuid.UUID] = None
    selling_price: Decimal
    currency: str = Field("INR", max_length=3)
    effective_from: datetime
    effective_to: Optional[datetime] = None


class StationPriceResponse(StationPriceCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    node_id: uuid.UUID
    created_by: Optional[uuid.UUID]
    approved_by: Optional[uuid.UUID]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── Shift ────────────────────────────────────────────────────────────────────

class ShiftCreate(BaseModel):
    shift_number: str = Field(..., max_length=50)
    assigned_to: Optional[uuid.UUID] = None


class ShiftResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    node_id: uuid.UUID
    shift_number: str
    status: ShiftStatus
    assigned_to: Optional[uuid.UUID]
    open_time: Optional[datetime]
    close_time: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── MeterReading ─────────────────────────────────────────────────────────────

class MeterReadingCreate(BaseModel):
    nozzle_id: uuid.UUID
    reading_type: ReadingType
    reading_value: Decimal


class MeterReadingResponse(MeterReadingCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    shift_id: uuid.UUID
    recorded_by: Optional[uuid.UUID]
    recorded_at: datetime
    is_corrected: bool
    model_config = ConfigDict(from_attributes=True)


class ReadingCorrectionCreate(BaseModel):
    corrected_value: Decimal
    reason: str


class ReadingCorrectionResponse(ReadingCorrectionCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    reading_id: uuid.UUID
    original_value: Decimal
    corrected_by: Optional[uuid.UUID]
    verified_by: Optional[uuid.UUID]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── ShiftSalesRecord ─────────────────────────────────────────────────────────

class PaymentBreakdownCreate(BaseModel):
    payment_method: str = Field(..., max_length=50)
    amount: Decimal


class ShiftCloseRequest(BaseModel):
    actual_cash: Decimal
    payment_breakdown: List[PaymentBreakdownCreate]


class ShiftSalesResponse(BaseModel):
    id: uuid.UUID
    shift_id: uuid.UUID
    total_volume_litres: Decimal
    expected_cash: Decimal
    actual_cash: Decimal
    variance: Decimal
    has_exception: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── FuelReceipt ──────────────────────────────────────────────────────────────

class FuelReceiptCreate(BaseModel):
    receipt_number: str = Field(..., max_length=100)
    product_id: uuid.UUID
    receiving_tank_id: uuid.UUID
    supplier_name: str = Field(..., max_length=255)
    tanker_number: Optional[str] = Field(None, max_length=100)
    ordered_qty: Decimal
    delivered_qty: Decimal
    received_qty: Decimal
    uom_code: str = Field(..., max_length=20)
    receipt_date: datetime
    indent_id: Optional[uuid.UUID] = None
    loading_id: Optional[uuid.UUID] = None


class FuelReceiptResponse(FuelReceiptCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    node_id: uuid.UUID
    status: FuelReceiptStatus
    received_by: Optional[uuid.UUID]
    verified_by: Optional[uuid.UUID]
    created_at: datetime
    updated_at: datetime
    indent_id: Optional[uuid.UUID] = None
    loading_id: Optional[uuid.UUID] = None
    model_config = ConfigDict(from_attributes=True)


# ── CreditCustomer ───────────────────────────────────────────────────────────

class CreditCustomerCreate(BaseModel):
    name: str = Field(..., max_length=255)
    account_code: str = Field(..., max_length=50)
    credit_limit: Decimal


class CreditCustomerResponse(CreditCustomerCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    node_id: uuid.UUID
    is_active: bool
    current_utilisation: Decimal
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CreditTransactionCreate(BaseModel):
    amount: Decimal
    volume_litres: Optional[Decimal] = None
    shift_id: Optional[uuid.UUID] = None
    description: Optional[str] = Field(None, max_length=255)


class CreditTransactionResponse(CreditTransactionCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    customer_id: uuid.UUID
    created_by: Optional[uuid.UUID]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CreditPaymentCreate(BaseModel):
    amount: Decimal
    payment_method: str = Field(..., max_length=50)
    reference: Optional[str] = Field(None, max_length=100)


class CreditPaymentResponse(CreditPaymentCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    customer_id: uuid.UUID
    received_by: Optional[uuid.UUID]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── ComplianceItem ───────────────────────────────────────────────────────────

class ComplianceItemCreate(BaseModel):
    item_type: str = Field(..., max_length=100)
    authority: str = Field(..., max_length=255)
    reference_number: Optional[str] = Field(None, max_length=100)
    issue_date: Optional[datetime] = None
    expiry_date: Optional[datetime] = None
    alert_days: int = 30
    document_id: Optional[uuid.UUID] = None


class ComplianceItemResponse(ComplianceItemCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    node_id: uuid.UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── MaintenanceRequest ───────────────────────────────────────────────────────

class MaintenanceRequestCreate(BaseModel):
    request_number: str = Field(..., max_length=50)
    maintenance_type: MaintenanceType
    asset_type: str = Field(..., max_length=50)
    asset_id: Optional[uuid.UUID] = None
    description: str
    vendor: Optional[str] = Field(None, max_length=255)
    estimated_cost: Optional[Decimal] = None


class MaintenanceRequestResponse(MaintenanceRequestCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    node_id: uuid.UUID
    status: MaintenanceStatus
    actual_cost: Optional[Decimal]
    reported_by: Optional[uuid.UUID]
    assigned_to: Optional[uuid.UUID]
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# ── StationAudit ─────────────────────────────────────────────────────────────

class AuditFindingCreate(BaseModel):
    category: AuditFindingCategory
    description: str
    system_value: Optional[Decimal] = None
    observed_value: Optional[Decimal] = None
    variance: Optional[Decimal] = None
    evidence: Optional[str] = None
    corrective_action: Optional[str] = None


class AuditFindingResponse(AuditFindingCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    audit_id: uuid.UUID
    closed_at: Optional[datetime]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class StationAuditCreate(BaseModel):
    audit_number: str = Field(..., max_length=50)
    audit_date: datetime


class StationAuditResponse(StationAuditCreate):
    id: uuid.UUID
    tenant_id: uuid.UUID
    node_id: uuid.UUID
    status: StationAuditStatus
    conducted_by: Optional[uuid.UUID]
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)
