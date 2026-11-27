"""Pydantic v2 schemas for Distribution Network (NET)."""
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field
from app.domains.net.models import AgreementType, AgreementStatus, GuaranteeStatus, CreditProfileStatus


class PartnerAgreementCreate(BaseModel):
    relationship_id: uuid.UUID
    agreement_number: str = Field(..., max_length=50)
    agreement_type: AgreementType = AgreementType.DEALERSHIP
    validity_start: date
    validity_end: Optional[date] = None
    product_scope: Optional[List[uuid.UUID]] = None
    terms_and_conditions: Optional[str] = None


class PartnerAgreementResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    relationship_id: uuid.UUID
    agreement_number: str
    agreement_type: AgreementType
    status: AgreementStatus
    validity_start: date
    validity_end: Optional[date] = None
    product_scope: List[uuid.UUID] = []
    terms_and_conditions: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CreditProfileSet(BaseModel):
    partner_id: uuid.UUID
    credit_limit: Decimal
    credit_days: int = 15
    temp_limit: Optional[Decimal] = None
    temp_expiry: Optional[date] = None


class CreditProfileResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    partner_id: uuid.UUID
    credit_limit: Decimal
    credit_days: int
    temporary_enhancement_limit: Optional[Decimal] = None
    enhancement_expiry: Optional[date] = None
    is_blocked_overdue: bool
    status: CreditProfileStatus
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class BankGuaranteeCreate(BaseModel):
    partner_id: uuid.UUID
    bg_number: str = Field(..., max_length=100)
    issuing_bank: str = Field(..., max_length=255)
    amount: Decimal
    valid_from: date
    expiry_date: date
    claim_period_days: int = 30


class BankGuaranteeResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    partner_id: uuid.UUID
    bg_number: str
    issuing_bank: str
    amount: Decimal
    valid_from: date
    expiry_date: date
    claim_period_days: int
    status: GuaranteeStatus
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class SecurityDepositCreate(BaseModel):
    partner_id: uuid.UUID
    reference_number: str = Field(..., max_length=100)
    amount: Decimal
    deposit_date: date
    interest_bearing: bool = False
    interest_rate: Optional[Decimal] = None


class SecurityDepositResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    partner_id: uuid.UUID
    reference_number: str
    amount: Decimal
    deposit_date: date
    interest_bearing: bool
    interest_rate: Optional[Decimal] = None
    status: GuaranteeStatus
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class TerritoryOutletMappingCreate(BaseModel):
    region_id: uuid.UUID
    node_id: uuid.UUID
    effective_from: date
    effective_to: Optional[date] = None


class TerritoryOutletMappingResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    region_id: uuid.UUID
    node_id: uuid.UUID
    effective_from: date
    effective_to: Optional[date] = None
    is_active: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
