"""Platform control plane router for administrative oversight."""
import uuid
from typing import Annotated, List
from pydantic import BaseModel, ConfigDict
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func

from app.core.database import tenant_session, migrator_engine
from app.core.dependencies import TupleSessionContext, require_permission
from app.domains.platform.models import Tenant, TenantType, TenantStatus, SessionRecord, SessionStatus

router = APIRouter(prefix="/platform", tags=["Platform Control"])


class TenantCreateRequest(BaseModel):
    name: str
    slug: str
    tenant_type: TenantType = TenantType.DEALER


class TenantSummaryResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    tenant_type: str
    status: str
    model_config = ConfigDict(from_attributes=True)


class PlatformStatsResponse(BaseModel):
    active_tenants: int
    active_sessions: int
    api_errors_1h: int
    pending_migrations: int
    system_version: str


@router.get("/stats", response_model=PlatformStatsResponse)
async def get_platform_stats(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("platform:admin"))],
):
    """Retrieve platform health and operational counts for control plane."""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
    session_factory = async_sessionmaker(migrator_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        t_res = await session.execute(select(func.count(Tenant.id)).where(Tenant.status == "ACTIVE"))
        active_tenants = t_res.scalar() or 0

        s_res = await session.execute(
            select(func.count(SessionRecord.id)).where(SessionRecord.status == SessionStatus.ACTIVE)
        )
        active_sessions = s_res.scalar() or 0

    return PlatformStatsResponse(
        active_tenants=active_tenants,
        active_sessions=active_sessions,
        api_errors_1h=0,
        pending_migrations=0,
        system_version="2.0.0",
    )


@router.get("/tenants", response_model=List[TenantSummaryResponse])
async def list_tenants(
    ctx: Annotated[TupleSessionContext, Depends(require_permission("platform:admin"))],
):
    """List all registered tenants across the system."""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
    session_factory = async_sessionmaker(migrator_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        res = await session.execute(select(Tenant).order_by(Tenant.name))
        return list(res.scalars().all())


@router.post("/tenants", response_model=TenantSummaryResponse, status_code=201)
async def create_tenant(
    body: TenantCreateRequest,
    ctx: Annotated[TupleSessionContext, Depends(require_permission("platform:admin"))],
):
    """Provision a new tenant in the platform control plane."""
    new_tenant_id = uuid.uuid4()
    async with tenant_session(new_tenant_id) as session:
        tenant = Tenant(
            id=new_tenant_id,
            name=body.name,
            slug=body.slug.lower().strip(),
            tenant_type=body.tenant_type,
            status=TenantStatus.ACTIVE,
        )
        session.add(tenant)
        await session.flush()
        return tenant
