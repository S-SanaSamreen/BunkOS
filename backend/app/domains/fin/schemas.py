"""Pydantic v2 schemas for Commercial Finance and Settlement (FIN)."""
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field
from app.domains.fin.models import PartyEntryType, InvoiceStatus, PaymentMethod


class PartyLedgerEntryCreate(BaseModel):
    partner_id: uuid.UUID
    entry_date: date
    entry_type: PartyEntryType
    document_number: str = Field(..., max_length=50)
    debit_amount: Decimal = Decimal("0.0000")
    credit_amount: Decimal = Decimal("0.0000")
    reference_details: Optional[str] = None


class PartyLedgerEntryResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    partner_id: uuid.UUID
    entry_date: date
    entry_type: PartyEntryType
    document_number: str
    debit_amount: Decimal
    credit_amount: Decimal
    running_balance: Decimal
    reference_details: Optional[str] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CommercialInvoiceItemResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    quantity_litres: Decimal
    unit_price: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    model_config = ConfigDict(from_attributes=True)


class CommercialInvoiceGenerateRequest(BaseModel):
    indent_id: uuid.UUID
    partner_id: uuid.UUID
    credit_days: int = 15


class CommercialInvoiceResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    partner_id: uuid.UUID
    indent_id: Optional[uuid.UUID] = None
    invoice_number: str
    invoice_date: date
    due_date: date
    subtotal_amount: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    paid_amount: Decimal
    status: InvoiceStatus
    items: List[CommercialInvoiceItemResponse] = []
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class CommercialPaymentCreate(BaseModel):
    partner_id: uuid.UUID
    payment_method: PaymentMethod
    amount: Decimal
    payment_date: date = Field(default_factory=date.today)
    reference_number: Optional[str] = None
    invoice_id: Optional[uuid.UUID] = None


class CommercialPaymentResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    partner_id: uuid.UUID
    payment_number: str
    payment_date: date
    payment_method: PaymentMethod
    amount: Decimal
    reference_number: Optional[str] = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
