"""Platform and tenancy domain services.

Encapsulates hierarchy navigation, partner relationship verification,
and contracted partner data-sharing policy evaluation (SRS §3.2, AC-12).
"""

from datetime import date
from typing import List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.platform.models import (
    DataSharingPolicy,
    Node,
    PartnerRelationship,
    RelationshipStatus,
    Tenant,
    TenantStatus,
)


class TenancyService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_tenant(self, tenant_data: dict) -> Tenant:
        tenant = Tenant(**tenant_data)
        self.session.add(tenant)
        await self.session.flush()
        return tenant

    async def get_tenant(self, tenant_id: uuid.UUID) -> Optional[Tenant]:
        result = await self.session.execute(select(Tenant).where(Tenant.id == tenant_id))
        return result.scalar_one_or_none()

    async def create_node(self, node_data: dict) -> Node:
        node = Node(**node_data)
        self.session.add(node)
        await self.session.flush()
        return node

    async def get_node(self, node_id: uuid.UUID) -> Optional[Node]:
        result = await self.session.execute(select(Node).where(Node.id == node_id))
        return result.scalar_one_or_none()

    async def list_tenant_nodes(self, tenant_id: uuid.UUID) -> List[Node]:
        result = await self.session.execute(
            select(Node).where(Node.tenant_id == tenant_id, Node.is_active.is_(True))
        )
        return list(result.scalars().all())


class PartnerService:
    """Trading partner relationship and contracted visibility service (SRS AC-12)."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_relationship(self, relationship_data: dict) -> PartnerRelationship:
        relationship = PartnerRelationship(**relationship_data)
        self.session.add(relationship)
        await self.session.flush()
        return relationship

    async def create_data_sharing_policy(self, policy_data: dict) -> DataSharingPolicy:
        policy = DataSharingPolicy(**policy_data)
        self.session.add(policy)
        await self.session.flush()
        return policy

    async def get_active_relationship(
        self,
        source_tenant_id: uuid.UUID,
        target_tenant_id: uuid.UUID,
        check_date: Optional[date] = None,
    ) -> Optional[PartnerRelationship]:
        """Verify active trading partner relationship between two tenants."""
        target_date = check_date or date.today()
        query = select(PartnerRelationship).where(
            PartnerRelationship.source_tenant_id == source_tenant_id,
            PartnerRelationship.target_tenant_id == target_tenant_id,
            PartnerRelationship.status == RelationshipStatus.ACTIVE,
            PartnerRelationship.validity_start <= target_date,
            (PartnerRelationship.validity_end.is_(None) | (PartnerRelationship.validity_end >= target_date)),
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_active_sharing_policy(
        self,
        relationship_id: uuid.UUID,
        check_date: Optional[date] = None,
    ) -> Optional[DataSharingPolicy]:
        """Get active data-sharing policy for a relationship."""
        target_date = check_date or date.today()
        query = select(DataSharingPolicy).where(
            DataSharingPolicy.relationship_id == relationship_id,
            DataSharingPolicy.is_active.is_(True),
            DataSharingPolicy.validity_start <= target_date,
            (DataSharingPolicy.validity_end.is_(None) | (DataSharingPolicy.validity_end >= target_date)),
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def can_access_partner_node(
        self,
        viewer_tenant_id: uuid.UUID,
        owner_tenant_id: uuid.UUID,
        node_id: uuid.UUID,
        check_date: Optional[date] = None,
    ) -> bool:
        """Enforces SRS AC-12: A viewer tenant can only access partner nodes within explicit contracted sharing scope."""
        if viewer_tenant_id == owner_tenant_id:
            return True

        # Check upstream or downstream relationship
        rel = await self.get_active_relationship(viewer_tenant_id, owner_tenant_id, check_date)
        if not rel:
            rel = await self.get_active_relationship(owner_tenant_id, viewer_tenant_id, check_date)

        if not rel:
            return False

        # Evaluate policy
        policy = await self.get_active_sharing_policy(rel.id, check_date)
        if not policy:
            return False

        # Node must be in contracted shared_node_ids
        return node_id in policy.shared_node_ids

    async def get_visible_partner_nodes(
        self,
        viewer_tenant_id: uuid.UUID,
        owner_tenant_id: uuid.UUID,
        check_date: Optional[date] = None,
    ) -> List[Node]:
        """Returns only partner nodes authorized by explicit contracted policy (SRS AC-12)."""
        if viewer_tenant_id == owner_tenant_id:
            res = await self.session.execute(select(Node).where(Node.tenant_id == owner_tenant_id))
            return list(res.scalars().all())

        rel = await self.get_active_relationship(viewer_tenant_id, owner_tenant_id, check_date)
        if not rel:
            rel = await self.get_active_relationship(owner_tenant_id, viewer_tenant_id, check_date)

        if not rel:
            return []

        policy = await self.get_active_sharing_policy(rel.id, check_date)
        if not policy or not policy.shared_node_ids:
            return []

        # Return only shared nodes
        query = select(Node).where(
            Node.tenant_id == owner_tenant_id,
            Node.id.in_(policy.shared_node_ids),
            Node.is_active.is_(True),
        )
        res = await self.session.execute(query)
        return list(res.scalars().all())
