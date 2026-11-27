"""Pydantic v2 schemas for Commercial Operations (COM)."""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from app.domains.com.models import (
    AuthStatus,
    B2BAccountStatus,
    B2BLedgerEntryType,
    ContractStatus,
    FleetAssetStatus,
)


class B2BAccountCreate(BaseModel):
    account_code: str = Field(..., max_length=50)
    company_name: str = Field(..., max_length=255)
    tax_id: Optional[str] = None
    credit_limit: Decimal
    billing_cycle_days: int = 30


class B2BAccountResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    account_code: str
    company_name: str
    tax_id: Optional[str] = None
    credit_limit: Decimal
    current_balance: Decimal
    billing_cycle_days: int
    status: B2BAccountStatus
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class FleetVehicleCreate(BaseModel):
    account_id: uuid.UUID
    registration_number: str = Field(..., max_length=50)
    vehicle_type: str = "TRUCK"
    allowed_product_codes: List[str] = ["HSD", "MS"]
    monthly_limit_litres: Decimal = Decimal("5000.0000")


class FleetVehicleResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    account_id: uuid.UUID
    registration_number: str
    vehicle_type: str
    allowed_product_codes: List[str]
    monthly_limit_litres: Decimal
    status: FleetAssetStatus
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class FuelCardCreate(BaseModel):
    account_id: uuid.UUID
    card_number: str = Field(..., max_length=50)
    vehicle_id: Optional[uuid.UUID] = None
    daily_limit_amount: Decimal = Decimal("50000.0000")


class FuelCardStatusUpdate(BaseModel):
    status: FleetAssetStatus


class FuelCardResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    account_id: uuid.UUID
    vehicle_id: Optional[uuid.UUID] = None
    card_number: str
    daily_limit_amount: Decimal
    status: FleetAssetStatus
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class BulkSupplyContractCreate(BaseModel):
    account_id: uuid.UUID
    product_id: uuid.UUID
    contract_number: str = Field(..., max_length=50)
    committed_volume_kl: Decimal
    contracted_rate_per_litre: Decimal
    valid_from: date
    valid_to: Optional[date] = None


class BulkSupplyContractResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    account_id: uuid.UUID
    product_id: uuid.UUID
    contract_number: str
    committed_volume_kl: Decimal
    contracted_rate_per_litre: Decimal
    valid_from: date
    valid_to: Optional[date] = None
    status: ContractStatus
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class FleetDispenseAuthCreate(BaseModel):
    account_id: uuid.UUID
    node_id: uuid.UUID
    product_id: uuid.UUID
    quantity_litres: Decimal
    unit_price: Decimal
    vehicle_id: Optional[uuid.UUID] = None
    card_id: Optional[uuid.UUID] = None


class FleetDispenseAuthResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    auth_code: str
    account_id: uuid.UUID
    vehicle_id: Optional[uuid.UUID] = None
    card_id: Optional[uuid.UUID] = None
    node_id: uuid.UUID
    product_id: uuid.UUID
    quantity_litres: Decimal
    unit_price: Decimal
    total_amount: Decimal
    status: AuthStatus
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class B2BPaymentCreate(BaseModel):
    account_id: uuid.UUID
    amount: Decimal
    reference_number: str = Field(..., max_length=50)


class B2BLedgerEntryResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    account_id: uuid.UUID
    entry_date: date
    entry_type: B2BLedgerEntryType
    document_number: str
    debit_amount: Decimal
    credit_amount: Decimal
    running_balance: Decimal
    description: Optional[str] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
