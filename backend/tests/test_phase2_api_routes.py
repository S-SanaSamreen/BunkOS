"""End-to-end API tests for Phase 2 Distribution Network & Platform Control routers."""

from datetime import date, timedelta
from decimal import Decimal
import uuid

from httpx import AsyncClient
import pytest

from app.core.config import settings
from app.core.database import tenant_session
from app.domains.master_data.models import Product, ProductCategory
from app.domains.platform.auth_service import AuthService
from app.domains.platform.models import (
    BusinessUnit,
    Enterprise,
    LegalEntity,
    Node,
    NodeType,
    PartnerRelationship,
    Permission,
    Region,
    RelationshipStatus,
    RelationshipType,
    Role,
    RoleAssignment,
    RolePermission,
    Tenant,
    TenantStatus,
    TenantType,
)


@pytest.fixture
async def phase2_api_context(async_client: AsyncClient):
    """Provision tenant, org hierarchy, partner, product, user/permissions, and login token."""
    t_id = uuid.uuid4()
    partner_t_id = uuid.uuid4()
    depot_node_id = uuid.uuid4()
    station_node_id = uuid.uuid4()
    relationship_id = uuid.uuid4()
    product_id = uuid.uuid4()
    email = f"netadmin-{t_id.hex[:6]}@bunkos.demo"
    password = "TestPassword123!"

    async with tenant_session(partner_t_id) as session:
        session.add(
            Tenant(
                id=partner_t_id,
                name="API Test Dealer",
                slug=f"api-dealer-{partner_t_id.hex[:6]}",
                tenant_type=TenantType.DEALER,
                status=TenantStatus.ACTIVE,
            )
        )
        await session.flush()

    async with tenant_session(t_id) as session:
        session.add(
            Tenant(
                id=t_id,
                name="API Test Distributor",
                slug=f"api-dist-{t_id.hex[:6]}",
                tenant_type=TenantType.MAIN_DISTRIBUTOR,
                status=TenantStatus.ACTIVE,
            )
        )
        await session.flush()

        ent_id = uuid.uuid4()
        bu_id = uuid.uuid4()
        le_id = uuid.uuid4()
        region_id = uuid.uuid4()

        session.add(Enterprise(id=ent_id, tenant_id=t_id, name="Test Ent", code=f"ENT-{t_id.hex[:4]}"))
        await session.flush()
        session.add(BusinessUnit(id=bu_id, tenant_id=t_id, enterprise_id=ent_id, name="Test BU", code=f"BU-{t_id.hex[:4]}"))
        await session.flush()
        session.add(LegalEntity(id=le_id, tenant_id=t_id, business_unit_id=bu_id, name="Test LE"))
        await session.flush()
        session.add(Region(id=region_id, tenant_id=t_id, legal_entity_id=le_id, name="West Zone", code=f"WZ-{t_id.hex[:4]}"))
        await session.flush()

        session.add(
            Node(
                id=depot_node_id,
                tenant_id=t_id,
                region_id=region_id,
                name="Mumbai Terminal",
                code=f"DPT-{depot_node_id.hex[:6]}",
                node_type=NodeType.DEPOT,
            )
        )
        session.add(
            Node(
                id=station_node_id,
                tenant_id=t_id,
                region_id=region_id,
                name="Pune Highway RO",
                code=f"STN-{station_node_id.hex[:6]}",
                node_type=NodeType.STATION,
            )
        )
        await session.flush()

        session.add(
            PartnerRelationship(
                id=relationship_id,
                source_tenant_id=t_id,
                target_tenant_id=partner_t_id,
                relationship_type=RelationshipType.OMC_DEALER,
                contract_ref="REF-API-001",
                validity_start=date.today(),
                status=RelationshipStatus.ACTIVE,
                credit_limit=Decimal("500000.0000"),
                credit_terms_days=15,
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

        auth_service = AuthService(session)
        user = await auth_service.create_user(email=email, password=password, full_name="Network Admin")
        role_id = uuid.uuid4()
        session.add(Role(id=role_id, tenant_id=t_id, code="NET_ADMIN", name="Network Admin"))
        await session.flush()

        for perm_code in ["platform:admin", "network:read", "network:manage"]:
            from sqlalchemy import select
            existing = (await session.execute(select(Permission).where(Permission.code == perm_code))).scalar_one_or_none()
            if existing:
                perm_id = existing.id
            else:
                perm_id = uuid.uuid4()
                session.add(Permission(id=perm_id, code=perm_code, name=perm_code, domain="network"))
                await session.flush()
            session.add(RolePermission(role_id=role_id, permission_id=perm_id))

        session.add(RoleAssignment(user_id=user.id, role_id=role_id, tenant_id=t_id))
        await session.flush()

    login_resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(t_id)},
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    token = login_resp.json()["access_token"]

    return {
        "headers": {"Authorization": f"Bearer {token}"},
        "tenant_id": t_id,
        "depot_node_id": depot_node_id,
        "station_node_id": station_node_id,
        "relationship_id": relationship_id,
        "product_id": product_id,
    }


@pytest.mark.asyncio
async def test_platform_control_api(async_client: AsyncClient, phase2_api_context):
    """Verify platform stats and tenant listing endpoints."""
    headers = phase2_api_context["headers"]

    res_stats = await async_client.get(f"{settings.API_V1_STR}/platform/stats", headers=headers)
    assert res_stats.status_code == 200
    stats = res_stats.json()
    assert stats["active_tenants"] >= 1
    assert stats["system_version"] == "2.0.0"

    res_tenants = await async_client.get(f"{settings.API_V1_STR}/platform/tenants", headers=headers)
    assert res_tenants.status_code == 200
    tenants = res_tenants.json()
    assert len(tenants) >= 1


@pytest.mark.asyncio
async def test_network_agreements_api(async_client: AsyncClient, phase2_api_context):
    """Verify creating and listing agreements via API."""
    headers = phase2_api_context["headers"]
    rel_id = str(phase2_api_context["relationship_id"])

    payload = {
        "relationship_id": rel_id,
        "agreement_number": f"AGR-API-{uuid.uuid4().hex[:6].upper()}",
        "agreement_type": "DEALERSHIP",
        "validity_start": str(date.today()),
        "terms_and_conditions": "Full distribution SLA with 15-day credit window",
    }
    res = await async_client.post(f"{settings.API_V1_STR}/network/agreements", json=payload, headers=headers)
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["agreement_number"] == payload["agreement_number"]
    assert data["status"] == "ACTIVE"

    res_list = await async_client.get(f"{settings.API_V1_STR}/network/agreements", headers=headers)
    assert res_list.status_code == 200
    assert len(res_list.json()) >= 1


@pytest.mark.asyncio
async def test_pricing_and_tax_api(async_client: AsyncClient, phase2_api_context):
    """Verify price build-up, tax rule creation and calculation endpoint."""
    headers = phase2_api_context["headers"]
    prod_id = str(phase2_api_context["product_id"])
    node_id = str(phase2_api_context["depot_node_id"])

    res_buildup = await async_client.post(
        f"{settings.API_V1_STR}/pricing/buildups",
        json={
            "product_id": prod_id,
            "location_node_id": node_id,
            "base_rate": "62.5000",
            "freight_rate": "2.5000",
            "dealer_margin": "3.5000",
        },
        headers=headers,
    )
    assert res_buildup.status_code == 201, res_buildup.text

    res_tax = await async_client.post(
        f"{settings.API_V1_STR}/pricing/tax-rules",
        json={
            "jurisdiction_code": "IN-MH",
            "product_id": prod_id,
            "tax_type": "EXCISE",
            "rate_type": "SPECIFIC_PER_UNIT",
            "rate_value": "15.0000",
        },
        headers=headers,
    )
    assert res_tax.status_code == 201, res_tax.text

    res_calc = await async_client.post(
        f"{settings.API_V1_STR}/pricing/calculate",
        json={
            "product_id": prod_id,
            "location_node_id": node_id,
            "jurisdiction_code": "IN-MH",
            "quantity_litres": "2000.0000",
        },
        headers=headers,
    )
    assert res_calc.status_code == 200, res_calc.text
    calc = res_calc.json()
    assert Decimal(str(calc["base_total"])) == Decimal("137000.0000")
    assert Decimal(str(calc["tax_total"])) == Decimal("30000.0000")
    assert Decimal(str(calc["gross_total"])) == Decimal("167000.0000")


@pytest.mark.asyncio
async def test_indents_and_commercial_finance_api(async_client: AsyncClient, phase2_api_context):
    """Verify indent lifecycle -> invoice generation -> settlement payment via API."""
    headers = phase2_api_context["headers"]
    dpt_id = str(phase2_api_context["depot_node_id"])
    stn_id = str(phase2_api_context["station_node_id"])
    prod_id = str(phase2_api_context["product_id"])
    rel_id = str(phase2_api_context["relationship_id"])

    res_ind = await async_client.post(
        f"{settings.API_V1_STR}/indents",
        json={
            "source_node_id": dpt_id,
            "destination_node_id": stn_id,
            "requested_delivery_date": str(date.today() + timedelta(days=1)),
            "partner_id": rel_id,
            "items": [
                {
                    "product_id": prod_id,
                    "requested_quantity_litres": "8000.0000",
                    "unit_price": "85.0000",
                    "tax_amount": "12000.0000",
                }
            ],
        },
        headers=headers,
    )
    assert res_ind.status_code == 201, res_ind.text
    ind = res_ind.json()
    indent_id = ind["id"]
    assert ind["status"] == "INDENT"

    res_tr = await async_client.post(
        f"{settings.API_V1_STR}/indents/{indent_id}/transition",
        json={"target_status": "VALIDATION"},
        headers=headers,
    )
    assert res_tr.status_code == 200, res_tr.text
    assert res_tr.json()["status"] == "VALIDATION"

    res_inv = await async_client.post(
        f"{settings.API_V1_STR}/commercial/invoices/generate",
        json={"indent_id": indent_id, "partner_id": rel_id, "credit_days": 15},
        headers=headers,
    )
    assert res_inv.status_code == 201, res_inv.text
    invoice = res_inv.json()
    assert Decimal(str(invoice["total_amount"])) == Decimal("692000.0000")

    res_bal = await async_client.get(f"{settings.API_V1_STR}/commercial/balance/{rel_id}", headers=headers)
    assert res_bal.status_code == 200
    assert Decimal(str(res_bal.json()["running_balance"])) == Decimal("692000.0000")

    res_pay = await async_client.post(
        f"{settings.API_V1_STR}/commercial/payments",
        json={
            "partner_id": rel_id,
            "payment_method": "BANK_TRANSFER",
            "amount": "200000.0000",
            "reference_number": "RTGS-AXIS-00991",
            "invoice_id": invoice["id"],
        },
        headers=headers,
    )
    assert res_pay.status_code == 201, res_pay.text

    res_bal2 = await async_client.get(f"{settings.API_V1_STR}/commercial/balance/{rel_id}", headers=headers)
    assert Decimal(str(res_bal2.json()["running_balance"])) == Decimal("492000.0000")
