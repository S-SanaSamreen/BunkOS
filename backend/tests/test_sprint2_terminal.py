"""Sprint 2 tests — Terminal Management (TRM-01 to TRM-09, GAP-01).

Covers:
- Tank CRUD (TRM-01)
- Terminal receipts create ledger entry (TRM-02/05)
- Gantry: create → authorise → load (TRM-03)
- Gantry: pre-checks must pass before authorise (TRM-03)
- Gantry: insufficient stock blocked (TRM-03/05)
- Weighbridge net weight and volume calculation (TRM-04)
- Stock ledger: opening + receipts - dispatches = closing (TRM-05)
- Manual adjustment posts to ledger (TRM-05)
- Permit to work: create and close (TRM-09)
- Permission boundary: terminal:view required (GAP-32)
- Permission boundary: terminal:manage required for writes (GAP-32)
"""

import uuid
from datetime import datetime, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import settings
from app.core.database import tenant_session
from app.domains.platform.auth_service import AuthService
from app.domains.platform.models import (
    Permission, Role, RoleAssignment, RolePermission, Tenant, TenantType, User,
)


# ── Helpers ───────────────────────────────────────────────────────────────────

@pytest.fixture
def tid() -> uuid.UUID:
    return uuid.uuid4()


async def _seed(tenant_id: uuid.UUID, email: str, perms: list[str]) -> str:
    """Seed tenant + user + role, return bearer token."""
    password = "Pass123!"
    async with tenant_session(tenant_id) as session:
        session.add(Tenant(
            id=tenant_id,
            name=f"T-{tenant_id.hex[:6]}",
            slug=f"t-{tenant_id.hex[:6]}",
            tenant_type=TenantType.OMC,
        ))
        await session.flush()
        auth = AuthService(session)
        await auth.create_user(email=email, password=password, full_name="TRM Tester")
        role = Role(id=uuid.uuid4(), tenant_id=tenant_id, code=f"r-{tenant_id.hex[:6]}", name="TRM Role")
        session.add(role)
        await session.flush()
        for code in perms:
            res = await session.execute(select(Permission).where(Permission.code == code))
            perm = res.scalar_one_or_none()
            if not perm:
                perm = Permission(id=uuid.uuid4(), code=code, name=code, domain=code.split(":")[0])
                session.add(perm)
                await session.flush()
            session.add(RolePermission(role_id=role.id, permission_id=perm.id))
        res = await session.execute(select(User).where(User.email == email))
        user = res.scalar_one()
        session.add(RoleAssignment(user_id=user.id, role_id=role.id, tenant_id=tenant_id))
    return password


async def _login(client: AsyncClient, tenant_id: uuid.UUID, email: str, password: str) -> dict:
    resp = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(tenant_id)},
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def _seed_node_product(tenant_id: uuid.UUID):
    """Return (node_id, product_id) seeded in the DB."""
    from app.domains.platform.models import Node, NodeType
    from app.domains.master_data.models import Product, ProductCategory
    node_id = uuid.uuid4()
    product_id = uuid.uuid4()
    async with tenant_session(tenant_id) as session:
        session.add(Node(
            id=node_id, tenant_id=tenant_id,
            name="Terminal Alpha", code=f"TRM-{node_id.hex[:4]}",
            node_type=NodeType.TERMINAL,
        ))
        session.add(Product(
            id=product_id, tenant_id=tenant_id,
            name="AGO", code=f"AGO-{product_id.hex[:4]}",
            category=ProductCategory.HIGH_SPEED_DIESEL,
            default_uom_code="KL", standard_uom_code="KL",
        ))
    return node_id, product_id


# ── TRM-01: Tank CRUD ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_and_list_tank(async_client: AsyncClient, tid: uuid.UUID):
    email = f"trm-tank-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ["terminal:view", "terminal:manage"])
    headers = await _login(async_client, tid, email, pw)
    node_id, product_id = await _seed_node_product(tid)

    resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/tanks",
        json={
            "node_id": str(node_id), "product_id": str(product_id),
            "tank_code": "TK-001", "label": "Tank 001",
            "capacity_kl": "5000.0", "dead_stock_kl": "50.0",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["tank_code"] == "TK-001"
    assert float(data["current_stock_kl"]) == 0.0

    resp = await async_client.get(f"{settings.API_V1_STR}/terminal/tanks", headers=headers)
    assert resp.status_code == 200
    assert any(t["tank_code"] == "TK-001" for t in resp.json())


# ── TRM-02/05: Receipt creates ledger entry ───────────────────────────────────

@pytest.mark.asyncio
async def test_receipt_updates_stock(async_client: AsyncClient, tid: uuid.UUID):
    email = f"trm-rcpt-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ["terminal:view", "terminal:manage"])
    headers = await _login(async_client, tid, email, pw)
    node_id, product_id = await _seed_node_product(tid)

    # Create tank
    tank_resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/tanks",
        json={"node_id": str(node_id), "product_id": str(product_id),
              "tank_code": "TK-R01", "label": "Tank R01", "capacity_kl": "10000"},
        headers=headers,
    )
    tank_id = tank_resp.json()["id"]

    # Post receipt
    resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/receipts",
        json={
            "tank_id": tank_id, "receipt_number": "RCP-001",
            "receipt_mode": "PIPELINE", "quantity_kl": "2000.0",
            "received_at": datetime.now(timezone.utc).isoformat(),
            "received_by": str(uuid.uuid4()),
        },
        headers=headers,
    )
    assert resp.status_code == 201

    # Ledger should show balance = 2000
    ledger = await async_client.get(f"{settings.API_V1_STR}/terminal/ledger/{tank_id}", headers=headers)
    assert ledger.status_code == 200
    entries = ledger.json()
    assert len(entries) == 1
    assert entries[0]["entry_type"] == "RECEIPT"
    assert float(entries[0]["balance_kl"]) == 2000.0


# ── TRM-03: Gantry create → authorise → load ─────────────────────────────────

@pytest.mark.asyncio
async def test_gantry_full_lifecycle(async_client: AsyncClient, tid: uuid.UUID):
    email = f"trm-gantry-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ["terminal:view", "terminal:manage"])
    headers = await _login(async_client, tid, email, pw)
    node_id, product_id = await _seed_node_product(tid)

    # Tank with 5000 KL stock
    tank_resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/tanks",
        json={"node_id": str(node_id), "product_id": str(product_id),
              "tank_code": "TK-G01", "label": "Tank G01", "capacity_kl": "10000"},
        headers=headers,
    )
    tank_id = tank_resp.json()["id"]
    # Seed stock via receipt
    await async_client.post(
        f"{settings.API_V1_STR}/terminal/receipts",
        json={"tank_id": tank_id, "receipt_number": "RCP-G01", "receipt_mode": "ROAD",
              "quantity_kl": "5000", "received_at": datetime.now(timezone.utc).isoformat(),
              "received_by": str(uuid.uuid4())},
        headers=headers,
    )

    # Create loading order
    order_resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/gantry",
        json={"tank_id": tank_id, "order_number": "GLO-001",
              "vehicle_number": "KA01AB1234", "driver_name": "John Driver",
              "authorised_qty_kl": "200"},
        headers=headers,
    )
    assert order_resp.status_code == 201
    order_id = order_resp.json()["id"]
    assert order_resp.json()["status"] == "PENDING"

    # Authorise
    auth_resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/gantry/{order_id}/authorise",
        json={"pre_checks_passed": True},
        headers=headers,
    )
    assert auth_resp.status_code == 200
    assert auth_resp.json()["status"] == "AUTHORISED"

    # Record load
    load_resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/gantry/{order_id}/load",
        json={"loaded_qty_kl": "198.5", "density_kg_l": "0.835"},
        headers=headers,
    )
    assert load_resp.status_code == 200
    assert load_resp.json()["status"] == "LOADED"

    # Ledger: receipt(+5000) + dispatch(-198.5) = 4801.5
    ledger = await async_client.get(f"{settings.API_V1_STR}/terminal/ledger/{tank_id}", headers=headers)
    entries = ledger.json()
    assert len(entries) == 2
    final_balance = float(entries[-1]["balance_kl"])
    assert abs(final_balance - 4801.5) < 0.01


@pytest.mark.asyncio
async def test_gantry_authorise_requires_pre_checks(async_client: AsyncClient, tid: uuid.UUID):
    email = f"trm-precheck-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ["terminal:view", "terminal:manage"])
    headers = await _login(async_client, tid, email, pw)
    node_id, product_id = await _seed_node_product(tid)

    tank_resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/tanks",
        json={"node_id": str(node_id), "product_id": str(product_id),
              "tank_code": "TK-PC01", "label": "Tank PC01", "capacity_kl": "5000"},
        headers=headers,
    )
    tank_id = tank_resp.json()["id"]
    order_resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/gantry",
        json={"tank_id": tank_id, "order_number": "GLO-PC01",
              "vehicle_number": "KA01XY9999", "driver_name": "Jane Driver",
              "authorised_qty_kl": "100"},
        headers=headers,
    )
    order_id = order_resp.json()["id"]

    resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/gantry/{order_id}/authorise",
        json={"pre_checks_passed": False},
        headers=headers,
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_gantry_load_blocked_insufficient_stock(async_client: AsyncClient, tid: uuid.UUID):
    email = f"trm-insuf-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ["terminal:view", "terminal:manage"])
    headers = await _login(async_client, tid, email, pw)
    node_id, product_id = await _seed_node_product(tid)

    tank_resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/tanks",
        json={"node_id": str(node_id), "product_id": str(product_id),
              "tank_code": "TK-IS01", "label": "Tank IS01", "capacity_kl": "5000"},
        headers=headers,
    )
    tank_id = tank_resp.json()["id"]
    # Only 100 KL in tank
    await async_client.post(
        f"{settings.API_V1_STR}/terminal/receipts",
        json={"tank_id": tank_id, "receipt_number": "RCP-IS01", "receipt_mode": "ROAD",
              "quantity_kl": "100", "received_at": datetime.now(timezone.utc).isoformat(),
              "received_by": str(uuid.uuid4())},
        headers=headers,
    )
    order_resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/gantry",
        json={"tank_id": tank_id, "order_number": "GLO-IS01",
              "vehicle_number": "KA01ZZ0001", "driver_name": "Bob Driver",
              "authorised_qty_kl": "500"},
        headers=headers,
    )
    order_id = order_resp.json()["id"]
    await async_client.post(
        f"{settings.API_V1_STR}/terminal/gantry/{order_id}/authorise",
        json={"pre_checks_passed": True}, headers=headers,
    )
    resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/gantry/{order_id}/load",
        json={"loaded_qty_kl": "500"},
        headers=headers,
    )
    assert resp.status_code == 422


# ── TRM-04: Weighbridge ───────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_weighbridge_net_and_volume(async_client: AsyncClient, tid: uuid.UUID):
    email = f"trm-wb-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ["terminal:view", "terminal:manage"])
    headers = await _login(async_client, tid, email, pw)
    node_id, product_id = await _seed_node_product(tid)

    tank_resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/tanks",
        json={"node_id": str(node_id), "product_id": str(product_id),
              "tank_code": "TK-WB01", "label": "Tank WB01", "capacity_kl": "5000"},
        headers=headers,
    )
    tank_id = tank_resp.json()["id"]
    await async_client.post(
        f"{settings.API_V1_STR}/terminal/receipts",
        json={"tank_id": tank_id, "receipt_number": "RCP-WB01", "receipt_mode": "ROAD",
              "quantity_kl": "1000", "received_at": datetime.now(timezone.utc).isoformat(),
              "received_by": str(uuid.uuid4())},
        headers=headers,
    )
    order_resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/gantry",
        json={"tank_id": tank_id, "order_number": "GLO-WB01",
              "vehicle_number": "KA01WB0001", "driver_name": "WB Driver",
              "authorised_qty_kl": "200"},
        headers=headers,
    )
    order_id = order_resp.json()["id"]
    await async_client.post(
        f"{settings.API_V1_STR}/terminal/gantry/{order_id}/authorise",
        json={"pre_checks_passed": True}, headers=headers,
    )
    await async_client.post(
        f"{settings.API_V1_STR}/terminal/gantry/{order_id}/load",
        json={"loaded_qty_kl": "200"}, headers=headers,
    )

    # gross=30000, tare=10000 → net=20000 kg; density=0.835 → vol=20000/0.835/1000≈23.952 KL
    resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/weighbridge",
        json={
            "loading_order_id": order_id,
            "gross_weight_kg": "30000", "tare_weight_kg": "10000",
            "density_kg_l": "0.835",
            "weighed_at": datetime.now(timezone.utc).isoformat(),
            "weighed_by": str(uuid.uuid4()),
        },
        headers=headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert float(data["net_weight_kg"]) == 20000.0
    assert data["volume_kl"] is not None
    assert float(data["volume_kl"]) > 0


# ── TRM-05: Manual adjustment ─────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_ledger_adjustment(async_client: AsyncClient, tid: uuid.UUID):
    email = f"trm-adj-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ["terminal:view", "terminal:manage"])
    headers = await _login(async_client, tid, email, pw)
    node_id, product_id = await _seed_node_product(tid)

    tank_resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/tanks",
        json={"node_id": str(node_id), "product_id": str(product_id),
              "tank_code": "TK-ADJ01", "label": "Tank ADJ01", "capacity_kl": "5000"},
        headers=headers,
    )
    tank_id = tank_resp.json()["id"]
    await async_client.post(
        f"{settings.API_V1_STR}/terminal/receipts",
        json={"tank_id": tank_id, "receipt_number": "RCP-ADJ01", "receipt_mode": "SHIP",
              "quantity_kl": "1000", "received_at": datetime.now(timezone.utc).isoformat(),
              "received_by": str(uuid.uuid4())},
        headers=headers,
    )

    # Post negative adjustment (evaporation loss)
    resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/ledger/adjustment",
        json={"tank_id": tank_id, "quantity_kl": "-5.0",
              "notes": "Evaporation loss", "entry_at": datetime.now(timezone.utc).isoformat()},
        headers=headers,
    )
    assert resp.status_code == 201
    assert resp.json()["entry_type"] == "ADJUSTMENT"
    assert float(resp.json()["balance_kl"]) == 995.0


# ── TRM-09: Permits to Work ───────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_permit_create_and_close(async_client: AsyncClient, tid: uuid.UUID):
    email = f"trm-ptw-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ["terminal:view", "terminal:manage"])
    headers = await _login(async_client, tid, email, pw)
    node_id, _ = await _seed_node_product(tid)

    resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/permits",
        json={
            "node_id": str(node_id), "permit_number": "PTW-001",
            "work_description": "Welding on tank roof",
            "permit_type": "HOT_WORK",
            "valid_from": datetime.now(timezone.utc).isoformat(),
            "valid_until": "2099-12-31T23:59:59+00:00",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    permit_id = resp.json()["id"]
    assert resp.json()["status"] == "OPEN"

    close_resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/permits/{permit_id}/close",
        headers=headers,
    )
    assert close_resp.status_code == 200
    assert close_resp.json()["status"] == "CLOSED"
    assert close_resp.json()["closed_at"] is not None


@pytest.mark.asyncio
async def test_permit_double_close_rejected(async_client: AsyncClient, tid: uuid.UUID):
    email = f"trm-ptw2-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ["terminal:view", "terminal:manage"])
    headers = await _login(async_client, tid, email, pw)
    node_id, _ = await _seed_node_product(tid)

    resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/permits",
        json={"node_id": str(node_id), "permit_number": "PTW-002",
              "work_description": "Electrical work", "permit_type": "ELECTRICAL",
              "valid_from": datetime.now(timezone.utc).isoformat(),
              "valid_until": "2099-12-31T23:59:59+00:00"},
        headers=headers,
    )
    permit_id = resp.json()["id"]
    await async_client.post(f"{settings.API_V1_STR}/terminal/permits/{permit_id}/close", headers=headers)
    resp2 = await async_client.post(f"{settings.API_V1_STR}/terminal/permits/{permit_id}/close", headers=headers)
    assert resp2.status_code == 422


# ── GAP-32: Permission boundaries ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_terminal_view_required(async_client: AsyncClient, tid: uuid.UUID):
    """User without terminal:view cannot list tanks."""
    email = f"trm-noview-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ["station:shift:enter"])
    headers = await _login(async_client, tid, email, pw)

    resp = await async_client.get(f"{settings.API_V1_STR}/terminal/tanks", headers=headers)
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_terminal_manage_required_for_writes(async_client: AsyncClient, tid: uuid.UUID):
    """User with only terminal:view cannot create a tank."""
    email = f"trm-readonly-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ["terminal:view"])
    headers = await _login(async_client, tid, email, pw)
    node_id, product_id = await _seed_node_product(tid)

    resp = await async_client.post(
        f"{settings.API_V1_STR}/terminal/tanks",
        json={"node_id": str(node_id), "product_id": str(product_id),
              "tank_code": "TK-RO01", "label": "RO Tank", "capacity_kl": "1000"},
        headers=headers,
    )
    assert resp.status_code == 403
