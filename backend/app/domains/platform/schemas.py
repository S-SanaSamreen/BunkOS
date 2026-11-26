"""Pydantic schemas for tenancy hierarchy and trading partner models."""

import uuid
from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field

from app.domains.platform.models import (
    NodeType,
    RelationshipStatus,
    RelationshipType,
    TenantStatus,
    TenantType,
)


class TenantBase(BaseModel):
    name: str = Field(..., max_length=255)
    slug: str = Field(..., max_length=100)
    tenant_type: TenantType
    status: TenantStatus = TenantStatus.ACTIVE
    country: str = Field("IN", max_length=2)
    currency: str = Field("INR", max_length=3)
    timezone: str = Field("Asia/Kolkata", max_length=50)


class TenantCreate(TenantBase):
    pass


class TenantResponse(TenantBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class NodeBase(BaseModel):
    name: str = Field(..., max_length=255)
    code: str = Field(..., max_length=50)
    node_type: NodeType
    region_id: Optional[uuid.UUID] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    address: Optional[str] = None
    is_active: bool = True


class NodeCreate(NodeBase):
    pass


class NodeResponse(NodeBase):
    id: uuid.UUID
    tenant_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class PartnerRelationshipBase(BaseModel):
    source_tenant_id: uuid.UUID
    target_tenant_id: uuid.UUID
    relationship_type: RelationshipType
    contract_ref: str = Field(..., max_length=100)
    validity_start: date
    validity_end: Optional[date] = None
    status: RelationshipStatus = RelationshipStatus.ACTIVE
    product_scope: List[str] = Field(default_factory=list)
    credit_limit: Optional[float] = None
    credit_terms_days: int = 0


class PartnerRelationshipCreate(PartnerRelationshipBase):
    pass


class PartnerRelationshipResponse(PartnerRelationshipBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


class DataSharingPolicyBase(BaseModel):
    relationship_id: uuid.UUID
    policy_name: str = Field(..., max_length=100)
    shared_node_ids: List[uuid.UUID] = Field(default_factory=list)
    can_view_inventory: bool = False
    can_view_orders: bool = False
    can_view_invoices: bool = False
    can_view_compliance: bool = False
    validity_start: date
    validity_end: Optional[date] = None
    is_active: bool = True


class DataSharingPolicyCreate(DataSharingPolicyBase):
    pass


class DataSharingPolicyResponse(DataSharingPolicyBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)
