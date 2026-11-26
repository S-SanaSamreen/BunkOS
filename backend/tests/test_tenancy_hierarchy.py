"""Tests for Tenancy Hierarchy and Trading Partner Data Sharing (SRS §3.1, §3.2, AC-12).

Verifies:
- Creation of full organizational hierarchy under tenant isolation.
- Cross-tenant denial for nodes and enterprises.
- Partner relationship lifecycle and date validity.
- Contracted data-sharing policy enforcement (SRS AC-12).
"""

from datetime import date, timedelta
import uuid
import pytest
from sqlalchemy import select

from app.core.database import tenant_session
from app.domains.platform.models import (
    BusinessUnit,
    DataSharingPolicy,
    Enterprise,
    LegalEntity,
    Node,
    NodeType,
    PartnerRelationship,
    Region,
    RelationshipStatus,
    RelationshipType,
    Tenant,
    TenantStatus,
    TenantType,
)
from app.domains.platform.services import PartnerService


@pytest.fixture
def omc_tenant_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
def distributor_tenant_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
def subdealer_tenant_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.mark.asyncio
async def test_hierarchy_creation_under_tenant_isolation(omc_tenant_id: uuid.UUID):
    """Proves full hierarchy (Enterprise -> BU -> LegalEntity -> Region -> Node) under tenant context."""
    async with tenant_session(omc_tenant_id) as session:
        # 1. Tenant
        tenant = Tenant(
            id=omc_tenant_id,
            name="Apex Petroleum OMC",
            slug=f"apex-{omc_tenant_id.hex[:6]}",
            tenant_type=TenantType.OMC,
            status=TenantStatus.ACTIVE,
        )
        session.add(tenant)
        await session.flush()

        # 2. Enterprise
        ent_id = uuid.uuid4()
        ent = Enterprise(id=ent_id, tenant_id=omc_tenant_id, name="Apex Refining & Marketing", code="APEX-CORP")
        session.add(ent)
        await session.flush()

        # 3. Business Unit
        bu_id = uuid.uuid4()
        bu = BusinessUnit(id=bu_id, tenant_id=omc_tenant_id, enterprise_id=ent_id, name="Retail Business Unit", code="BU-RET")
        session.add(bu)
        await session.flush()

        # 4. Legal Entity
        le_id = uuid.uuid4()
        le = LegalEntity(id=le_id, tenant_id=omc_tenant_id, business_unit_id=bu_id, name="Apex Retail Ltd", registration_number="CIN123456")
        session.add(le)
        await session.flush()

        # 5. Region
        reg_id = uuid.uuid4()
        reg = Region(id=reg_id, tenant_id=omc_tenant_id, legal_entity_id=le_id, name="Western Zone", code="WZ")
        session.add(reg)
        await session.flush()

        # 6. Node
        node_id = uuid.uuid4()
        node = Node(
            id=node_id,
            tenant_id=omc_tenant_id,
            region_id=reg_id,
            name="Mumbai Terminal",
            code="TRM-MUM-01",
            node_type=NodeType.TERMINAL,
        )
        session.add(node)
        await session.flush()

    # Query back in a new transaction
    async with tenant_session(omc_tenant_id) as session:
        res = await session.execute(select(Node).where(Node.id == node_id))
        fetched_node = res.scalar_one_or_none()
        assert fetched_node is not None
        assert fetched_node.name == "Mumbai Terminal"
        assert fetched_node.node_type == NodeType.TERMINAL


@pytest.mark.asyncio
async def test_cross_tenant_node_isolation(omc_tenant_id: uuid.UUID, distributor_tenant_id: uuid.UUID):
    """Proves that Tenant A cannot see Tenant B's nodes under database RLS."""
    node_omc_id = uuid.uuid4()
    node_dist_id = uuid.uuid4()

    # Seed OMC node
    async with tenant_session(omc_tenant_id) as session:
        session.add(Tenant(id=omc_tenant_id, name="OMC", slug=f"omc-{omc_tenant_id.hex[:6]}", tenant_type=TenantType.OMC))
        await session.flush()
        session.add(Node(id=node_omc_id, tenant_id=omc_tenant_id, name="OMC Refinery", code="REF-01", node_type=NodeType.REFINERY))

    # Seed Distributor node
    async with tenant_session(distributor_tenant_id) as session:
        session.add(Tenant(id=distributor_tenant_id, name="Distributor", slug=f"dist-{distributor_tenant_id.hex[:6]}", tenant_type=TenantType.MAIN_DISTRIBUTOR))
        await session.flush()
        session.add(Node(id=node_dist_id, tenant_id=distributor_tenant_id, name="Distributor Depot", code="DEP-01", node_type=NodeType.DEPOT))

    # Query as OMC: should see only OMC Refinery, never Distributor Depot
    async with tenant_session(omc_tenant_id) as session:
        res = await session.execute(select(Node))
        node_ids = [n.id for n in res.scalars().all()]
        assert node_omc_id in node_ids
        assert node_dist_id not in node_ids


@pytest.mark.asyncio
async def test_srs_ac12_contracted_partner_data_sharing(
    omc_tenant_id: uuid.UUID,
    subdealer_tenant_id: uuid.UUID,
):
    """Verifies SRS AC-12:

    Given a sub-dealer under a main distributor, when the OMC views its network,
    then it sees ONLY data in the contracted sharing scope.
    """
    station_shared_id = uuid.uuid4()
    station_private_id = uuid.uuid4()
    today = date.today()

    # 1. Seed Sub-Dealer Tenant and its two stations
    async with tenant_session(subdealer_tenant_id) as session:
        session.add(Tenant(id=subdealer_tenant_id, name="Highway Sub-Dealer", slug=f"sub-{subdealer_tenant_id.hex[:6]}", tenant_type=TenantType.SUB_DEALER))
        await session.flush()
        session.add(Node(id=station_shared_id, tenant_id=subdealer_tenant_id, name="Contracted Highway Station", code="STN-01", node_type=NodeType.STATION))
        session.add(Node(id=station_private_id, tenant_id=subdealer_tenant_id, name="Independent Private Outlet", code="STN-02", node_type=NodeType.STATION))

    # 2. Seed OMC Tenant
    async with tenant_session(omc_tenant_id) as session:
        session.add(Tenant(id=omc_tenant_id, name="Apex OMC", slug=f"apex-{omc_tenant_id.hex[:6]}", tenant_type=TenantType.OMC))
        await session.flush()

        # 3. Establish active trading partner relationship: OMC -> Sub-Dealer
        rel_id = uuid.uuid4()
        session.add(
            PartnerRelationship(
                id=rel_id,
                source_tenant_id=omc_tenant_id,
                target_tenant_id=subdealer_tenant_id,
                relationship_type=RelationshipType.OMC_DEALER,
                contract_ref="CONTRACT-APEX-SUB-2026",
                validity_start=today - timedelta(days=30),
                validity_end=today + timedelta(days=335),
                status=RelationshipStatus.ACTIVE,
                product_scope=["MS", "HSD"],
            )
        )
        await session.flush()

        # 4. Explicit Data Sharing Policy: shares ONLY station_shared_id
        policy_id = uuid.uuid4()
        session.add(
            DataSharingPolicy(
                id=policy_id,
                relationship_id=rel_id,
                policy_name="OMC Contracted Network Scope",
                shared_node_ids=[station_shared_id],
                can_view_inventory=True,
                can_view_orders=True,
                validity_start=today - timedelta(days=30),
                validity_end=today + timedelta(days=335),
                is_active=True,
            )
        )

    # 5. Evaluate AC-12 policy enforcement via PartnerService
    async with tenant_session(omc_tenant_id) as session:
        partner_service = PartnerService(session)

        # OMC checking access to contracted station: ALLOWED
        can_access_shared = await partner_service.can_access_partner_node(
            viewer_tenant_id=omc_tenant_id,
            owner_tenant_id=subdealer_tenant_id,
            node_id=station_shared_id,
        )
        assert can_access_shared is True

        # OMC checking access to private station: DENIED (AC-12)
        can_access_private = await partner_service.can_access_partner_node(
            viewer_tenant_id=omc_tenant_id,
            owner_tenant_id=subdealer_tenant_id,
            node_id=station_private_id,
        )
        assert can_access_private is False

        # Query visible nodes for Sub-Dealer: only station_shared_id returned
        visible_nodes = await partner_service.get_visible_partner_nodes(
            viewer_tenant_id=omc_tenant_id,
            owner_tenant_id=subdealer_tenant_id,
        )
        visible_node_ids = [n.id for n in visible_nodes]
        assert station_shared_id in visible_node_ids
        assert station_private_id not in visible_node_ids


@pytest.mark.asyncio
async def test_expired_partner_relationship_denies_access(
    omc_tenant_id: uuid.UUID,
    subdealer_tenant_id: uuid.UUID,
):
    """Proves that expired partner relationships immediately cease data access."""
    station_id = uuid.uuid4()
    past_date = date.today() - timedelta(days=100)
    expired_date = date.today() - timedelta(days=10)

    async with tenant_session(omc_tenant_id) as session:
        session.add(Tenant(id=omc_tenant_id, name="OMC Expired", slug=f"omc-exp-{omc_tenant_id.hex[:6]}", tenant_type=TenantType.OMC))
        await session.flush()

    async with tenant_session(subdealer_tenant_id) as session:
        session.add(Tenant(id=subdealer_tenant_id, name="SubDealer Expired", slug=f"sub-exp-{subdealer_tenant_id.hex[:6]}", tenant_type=TenantType.SUB_DEALER))
        await session.flush()

    async with tenant_session(omc_tenant_id) as session:
        rel_id = uuid.uuid4()
        session.add(
            PartnerRelationship(
                id=rel_id,
                source_tenant_id=omc_tenant_id,
                target_tenant_id=subdealer_tenant_id,
                relationship_type=RelationshipType.OMC_DEALER,
                contract_ref="EXPIRED-CONTRACT",
                validity_start=past_date,
                validity_end=expired_date,  # Expired 10 days ago
                status=RelationshipStatus.EXPIRED,
            )
        )
        await session.flush()
        session.add(
            DataSharingPolicy(
                id=uuid.uuid4(),
                relationship_id=rel_id,
                policy_name="Expired Scope",
                shared_node_ids=[station_id],
                validity_start=past_date,
                validity_end=expired_date,
            )
        )

    # Check access today
    async with tenant_session(omc_tenant_id) as session:
        partner_service = PartnerService(session)
        can_access = await partner_service.can_access_partner_node(
            viewer_tenant_id=omc_tenant_id,
            owner_tenant_id=subdealer_tenant_id,
            node_id=station_id,
        )
        assert can_access is False
