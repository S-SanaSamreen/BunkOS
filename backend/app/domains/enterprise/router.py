"""Enterprise Hierarchy & Topology API router."""

from typing import Annotated, List
import uuid
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from app.core.database import tenant_session
from app.core.dependencies import TupleSessionContext, require_permission
from app.domains.platform.models import (
    BusinessUnit,
    LegalEntity,
    Node,
    PartnerRelationship,
    Region,
)

router = APIRouter(prefix="/enterprise", tags=["Enterprise Hierarchy"])


class EnterpriseSummaryResponse(BaseModel):
    business_units: int
    legal_entities: int
    regions: int
    active_nodes: int
    partner_relationships: int


class NodeSummaryResponse(BaseModel):
    id: uuid.UUID
    name: str
    code: str
    node_type: str
    model_config = ConfigDict(from_attributes=True)


@router.get("/summary", response_model=EnterpriseSummaryResponse)
async def get_enterprise_summary(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("enterprise:read"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        bu_cnt = (await session.execute(select(func.count(BusinessUnit.id)).where(BusinessUnit.tenant_id == ctx.tenant_id))).scalar() or 0
        le_cnt = (await session.execute(select(func.count(LegalEntity.id)).where(LegalEntity.tenant_id == ctx.tenant_id))).scalar() or 0
        reg_cnt = (await session.execute(select(func.count(Region.id)).where(Region.tenant_id == ctx.tenant_id))).scalar() or 0
        node_cnt = (await session.execute(select(func.count(Node.id)).where(Node.tenant_id == ctx.tenant_id))).scalar() or 0
        rel_cnt = (await session.execute(select(func.count(PartnerRelationship.id)).where(PartnerRelationship.source_tenant_id == ctx.tenant_id))).scalar() or 0

        return EnterpriseSummaryResponse(
            business_units=bu_cnt,
            legal_entities=le_cnt,
            regions=reg_cnt,
            active_nodes=node_cnt,
            partner_relationships=rel_cnt,
        )


@router.get("/nodes", response_model=List[NodeSummaryResponse])
async def list_enterprise_nodes(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("enterprise:read"))],
):
    async with tenant_session(ctx.tenant_id) as session:
        res = await session.execute(
            select(Node).where(Node.tenant_id == ctx.tenant_id).order_by(Node.node_type, Node.name)
        )
        return list(res.scalars().all())
