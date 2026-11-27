"""Phase 3 Commercial Operations & Enterprise API Tests."""

from datetime import date
from decimal import Decimal
import uuid

from httpx import AsyncClient
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import ProgrammingError

from app.core.config import settings
from app.core.database import tenant_session
from app.domains.com.models import FleetAssetStatus
from app.domains.com.services import CommercialError, CommercialService
from app.domains.master_data.models import Product, ProductCategory
from app.domains.platform.auth_service import AuthService
from app.domains.platform.models import (
    BusinessUnit,
    Enterprise,
    LegalEntity,
    Node,
    NodeType,
    Permission,
    Region,
    Role,
    RoleAssignment,
    RolePermission,
    Tenant,
    TenantStatus,
    TenantType,
)


@pytest.fixture
async def phase3_context(async_client: AsyncClient):
    """Provision tenant, org hierarchy, station node, product, user/permissions, and login token."""
    t_id = uuid.uuid4()
    node_id = uuid.uuid4()
    product_id = uuid.uuid4()
    email = f"com-{t_id.hex[:6]}@bunkos.demo"
    password = "TestPassword123!"

    async with tenant_session(t_id) as session:
        session.add(
            Tenant(
                id=t_id,
                name="Phase 3 Fleet Corp",
                slug=f"p3-corp-{t_id.hex[:6]}",
                tenant_type=TenantType.OMC,
                status=TenantStatus.ACTIVE,
            )
        )
        await session.flush()

        ent_id = uuid.uuid4()
        bu_id = uuid.uuid4()
        le_id = uuid.uuid4()
        reg_id = uuid.uuid4()

        session.add(Enterprise(id=ent_id, tenant_id=t_id, name="P3 Enterprise", code=f"E-{t_id.hex[:4]}"))
        await session.flush()
        session.add(BusinessUnit(id=bu_id, tenant_id=t_id, enterprise_id=ent_id, name="P3 BU", code=f"B-{t_id.hex[:4]}"))
        await session.flush()
        session.add(LegalEntity(id=le_id, tenant_id=t_id, business_unit_id=bu_id, name="P3 Legal Entity"))
        await session.flush()
        session.add(Region(id=reg_id, tenant_id=t_id, legal_entity_id=le_id, name="South Zone", code=f"SZ-{t_id.hex[:4]}"))
        await session.flush()

        session.add(
            Node(
                id=node_id,
                tenant_id=t_id,
                region_id=reg_id,
                name="Highway Fleet Plaza",
                code=f"RO-{node_id.hex[:6]}",
                node_type=NodeType.STATION,
            )
        )
        session.add(
            Product(
                id=product_id,
                tenant_id=t_id,
                code=f"HSD-{product_id.hex[:6]}",
                name="High Speed Diesel",
                category=ProductCategory.HIGH_SPEED_DIESEL,
                default_uom_code="L",
                standard_uom_code="L",
            )
        )
        await session.flush()

        auth_svc = AuthService(session)
        user = await auth_svc.create_user(email=email, password=password, full_name="Commercial Manager")
        role_id = uuid.uuid4()
        session.add(Role(id=role_id, tenant_id=t_id, code="COM_MGR", name="Commercial Manager"))
        await session.flush()

        for perm_code in ["customer:read", "customer:portal", "enterprise:read"]:
            existing = (await session.execute(select(Permission).where(Permission.code == perm_code))).scalar_one_or_none()
            if existing:
                perm_id = existing.id
            else:
                perm_id = uuid.uuid4()
                session.add(Permission(id=perm_id, code=perm_code, name=perm_code, domain="commercial"))
                await session.flush()
            session.add(RolePermission(role_id=role_id, permission_id=perm_id))

        session.add(RoleAssignment(user_id=user.id, role_id=role_id, tenant_id=t_id))
        await session.flush()

    login_resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(t_id)},
    )
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]

    return {
        "tenant_id": t_id,
        "node_id": node_id,
        "product_id": product_id,
        "headers": {"Authorization": f"Bearer {token}"},
    }


@pytest.mark.asyncio
async def test_b2b_fleet_lifecycle_and_credit_enforcement(phase3_context):
    """Verify B2B account, vehicle, card, dispense capture, credit limit check & blocked card rejection."""
    t_id = phase3_context["tenant_id"]
    node_id = phase3_context["node_id"]
    prod_id = phase3_context["product_id"]
    svc = CommercialService()

    async with tenant_session(t_id) as session:
        acct = await svc.create_b2b_account(
            session, t_id, account_code="B2B-100", company_name="Deccan Haulage", credit_limit=Decimal("20000.0000")
        )
        vehicle = await svc.register_vehicle(
            session, t_id, acct.id, registration_number="MH12AB1234", monthly_limit_litres=Decimal("1000.0000")
        )
        card = await svc.issue_fuel_card(
            session, t_id, acct.id, card_number="7001-8899-0001", vehicle_id=vehicle.id, daily_limit_amount=Decimal("15000.0000")
        )

        # Valid dispense: 100L @ ₹90 = ₹9,000
        auth = await svc.authorize_and_capture_dispense(
            session, t_id, acct.id, node_id, prod_id, Decimal("100.0000"), Decimal("90.0000"), vehicle.id, card.id
        )
        assert auth.total_amount == Decimal("9000.0000")
        assert acct.current_balance == Decimal("9000.0000")

        # Exceeds credit limit: another 150L @ ₹90 = ₹13,500 -> projected ₹22,500 > ₹20,000
        with pytest.raises(CommercialError, match="exceeds credit limit"):
            await svc.authorize_and_capture_dispense(
                session, t_id, acct.id, node_id, prod_id, Decimal("150.0000"), Decimal("90.0000"), vehicle.id, card.id
            )

        # Block card -> subsequent dispense must fail
        await svc.set_card_status(session, t_id, card.id, FleetAssetStatus.BLOCKED)
        with pytest.raises(CommercialError, match="blocked"):
            await svc.authorize_and_capture_dispense(
                session, t_id, acct.id, node_id, prod_id, Decimal("10.0000"), Decimal("90.0000"), vehicle.id, card.id
            )


@pytest.mark.asyncio
async def test_b2b_ledger_immutability_trigger(phase3_context):
    """Verify database trigger rejects UPDATE or DELETE on b2b_ledger_entries."""
    t_id = phase3_context["tenant_id"]
    node_id = phase3_context["node_id"]
    prod_id = phase3_context["product_id"]
    svc = CommercialService()

    async with tenant_session(t_id) as session:
        acct = await svc.create_b2b_account(session, t_id, "B2B-LOCK", "Immutable Fleet", Decimal("50000.0000"))
        await svc.authorize_and_capture_dispense(
            session, t_id, acct.id, node_id, prod_id, Decimal("50.0000"), Decimal("90.0000")
        )
        ledger = await svc.get_b2b_ledger(session, t_id, acct.id)
        entry_id = ledger[0].id

    async with tenant_session(t_id) as session:
        with pytest.raises(ProgrammingError, match="Ledger entries are immutable"):
            await session.execute(text("UPDATE b2b_ledger_entries SET debit_amount = 0 WHERE id = :id"), {"id": entry_id})

    async with tenant_session(t_id) as session:
        with pytest.raises(ProgrammingError, match="Ledger entries are immutable"):
            await session.execute(text("DELETE FROM b2b_ledger_entries WHERE id = :id"), {"id": entry_id})


@pytest.mark.asyncio
async def test_phase3_rls_isolation(phase3_context):
    """Verify Tenant B cannot read Tenant A's B2B accounts or ledger entries."""
    t_id = phase3_context["tenant_id"]
    tenant_b = uuid.uuid4()
    svc = CommercialService()

    async with tenant_session(t_id) as session:
        await svc.create_b2b_account(session, t_id, "B2B-ISO", "Isolated Logistics", Decimal("100000.0000"))

    async with tenant_session(tenant_b) as session:
        session.add(Tenant(id=tenant_b, name="Tenant B", slug=f"tb-{tenant_b.hex[:6]}", tenant_type=TenantType.DEALER))
        await session.flush()
        cnt = (await session.execute(text("SELECT count(*) FROM b2b_accounts;"))).scalar()
        assert cnt == 0


@pytest.mark.asyncio
async def test_commercial_and_enterprise_api_routes(async_client: AsyncClient, phase3_context):
    """Verify end-to-end Phase 3 Commercial Ops and Enterprise API endpoints."""
    headers = phase3_context["headers"]
    node_id = str(phase3_context["node_id"])
    prod_id = str(phase3_context["product_id"])

    # 1. Enterprise summary & nodes
    res_sum = await async_client.get(f"{settings.API_V1_STR}/enterprise/summary", headers=headers)
    assert res_sum.status_code == 200
    assert res_sum.json()["active_nodes"] >= 1

    res_nodes = await async_client.get(f"{settings.API_V1_STR}/enterprise/nodes", headers=headers)
    assert res_nodes.status_code == 200
    assert len(res_nodes.json()) >= 1

    # 2. Create B2B Account, Vehicle, Card, Contract
    res_acct = await async_client.post(
        f"{settings.API_V1_STR}/commercial-ops/accounts",
        json={"account_code": "CORP-99", "company_name": "Apex Logistics", "credit_limit": "100000.0000"},
        headers=headers,
    )
    assert res_acct.status_code == 201
    acct_id = res_acct.json()["id"]

    res_veh = await async_client.post(
        f"{settings.API_V1_STR}/commercial-ops/vehicles",
        json={"account_id": acct_id, "registration_number": "KA01TR9999", "monthly_limit_litres": "5000"},
        headers=headers,
    )
    assert res_veh.status_code == 201
    veh_id = res_veh.json()["id"]

    res_card = await async_client.post(
        f"{settings.API_V1_STR}/commercial-ops/cards",
        json={"account_id": acct_id, "card_number": "FC-9999-0001", "vehicle_id": veh_id, "daily_limit_amount": "40000"},
        headers=headers,
    )
    assert res_card.status_code == 201
    card_id = res_card.json()["id"]

    res_contract = await async_client.post(
        f"{settings.API_V1_STR}/commercial-ops/contracts",
        json={
            "account_id": acct_id,
            "product_id": prod_id,
            "contract_number": "BLK-2026-01",
            "committed_volume_kl": "50.0000",
            "contracted_rate_per_litre": "88.5000",
            "valid_from": str(date.today()),
        },
        headers=headers,
    )
    assert res_contract.status_code == 201

    # 3. Authorize Dispense: 200L @ ₹90 = ₹18,000
    res_auth = await async_client.post(
        f"{settings.API_V1_STR}/commercial-ops/authorizations",
        json={
            "account_id": acct_id,
            "node_id": node_id,
            "product_id": prod_id,
            "quantity_litres": "200.0000",
            "unit_price": "90.0000",
            "vehicle_id": veh_id,
            "card_id": card_id,
        },
        headers=headers,
    )
    assert res_auth.status_code == 201
    assert Decimal(str(res_auth.json()["total_amount"])) == Decimal("18000.0000")

    # 4. Record Payment: ₹8,000 -> balance becomes ₹10,000
    res_pay = await async_client.post(
        f"{settings.API_V1_STR}/commercial-ops/payments",
        json={"account_id": acct_id, "amount": "8000.0000", "reference_number": "NEFT-8000"},
        headers=headers,
    )
    assert res_pay.status_code == 201
    assert Decimal(str(res_pay.json()["running_balance"])) == Decimal("10000.0000")
