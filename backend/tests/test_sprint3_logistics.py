"""Sprint 3 tests — Fleet Registry & Logistics Completion (GAP-02, LOG-04/05, GAP-11, GAP-30).

Covers:
- S3-T1: Transporter, TankTruck, Driver CRUD
- S3-T2: Vehicle/driver assignment on trips (inactive truck rejected)
- S3-T3: Seal verification at receipt (mismatch requires notes)
- S3-T4: Proof of Delivery; trip transitions to DELIVERED
- S3-T5: Freight rates and transporter invoice approval
- S3-T6: FuelReceipt accepts indent_id and loading_id linkage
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

ALL_LOG_PERMS = ["logistics:view", "logistics:manage", "logistics:dispatch", "logistics:receive"]


# ── Helpers ───────────────────────────────────────────────────────────────────

@pytest.fixture
def tid() -> uuid.UUID:
    return uuid.uuid4()


async def _seed(tenant_id: uuid.UUID, email: str, perms: list[str]) -> str:
    password = "Pass123!"
    async with tenant_session(tenant_id) as session:
        session.add(Tenant(id=tenant_id, name=f"T-{tenant_id.hex[:6]}", slug=f"t-{tenant_id.hex[:6]}", tenant_type=TenantType.OMC))
        await session.flush()
        auth = AuthService(session)
        await auth.create_user(email=email, password=password, full_name="LOG Tester")
        role = Role(id=uuid.uuid4(), tenant_id=tenant_id, code=f"r-{tenant_id.hex[:6]}", name="LOG Role")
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


async def _make_transporter(client: AsyncClient, headers: dict) -> str:
    resp = await client.post(
        f"{settings.API_V1_STR}/logistics/transporters",
        json={"name": f"Haul-{uuid.uuid4().hex[:4]}", "code": f"H-{uuid.uuid4().hex[:4]}"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _make_truck(client: AsyncClient, headers: dict, tp_id: str) -> str:
    resp = await client.post(
        f"{settings.API_V1_STR}/logistics/trucks",
        json={"transporter_id": tp_id, "registration_number": f"KA{uuid.uuid4().hex[:6].upper()}", "capacity_kl": "30"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _make_driver(client: AsyncClient, headers: dict, tp_id: str) -> str:
    resp = await client.post(
        f"{settings.API_V1_STR}/logistics/drivers",
        json={"transporter_id": tp_id, "full_name": "Test Driver", "license_number": f"DL{uuid.uuid4().hex[:8].upper()}"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def _make_trip(client: AsyncClient, headers: dict) -> tuple[str, str]:
    """Return (loading_id, trip_id)."""
    node_id = str(uuid.uuid4())
    product_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    lr = await client.post(
        f"{settings.API_V1_STR}/logistics/loadings",
        json={
            "loading_number": f"LDG-{uuid.uuid4().hex[:6]}",
            "terminal_node_id": node_id,
            "product_id": product_id,
            "loaded_qty_kl": 200,
            "vehicle_number": "KA01AB1234",
            "driver_name": "John",
            "loading_date": now,
        },
        headers=headers,
    )
    assert lr.status_code == 201, lr.text
    loading_id = lr.json()["id"]

    tr = await client.post(
        f"{settings.API_V1_STR}/logistics/trips",
        json={
            "trip_number": f"TRP-{uuid.uuid4().hex[:6]}",
            "loading_id": loading_id,
            "destination_node_id": node_id,
            "planned_qty_kl": 200,
        },
        headers=headers,
    )
    assert tr.status_code == 201, tr.text
    return loading_id, tr.json()["id"]


# ── S3-T1: Fleet Registry CRUD ────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_and_list_transporter(async_client: AsyncClient, tid: uuid.UUID):
    email = f"log-tp-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ALL_LOG_PERMS)
    headers = await _login(async_client, tid, email, pw)

    resp = await async_client.post(
        f"{settings.API_V1_STR}/logistics/transporters",
        json={"name": "SpeedHaul Ltd", "code": f"SHL-{tid.hex[:4]}", "contact_name": "Alice"},
        headers=headers,
    )
    assert resp.status_code == 201
    code = resp.json()["code"]

    lst = await async_client.get(f"{settings.API_V1_STR}/logistics/transporters", headers=headers)
    assert lst.status_code == 200
    assert any(t["code"] == code for t in lst.json())


@pytest.mark.asyncio
async def test_create_truck_and_driver(async_client: AsyncClient, tid: uuid.UUID):
    email = f"log-td-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ALL_LOG_PERMS)
    headers = await _login(async_client, tid, email, pw)
    tp_id = await _make_transporter(async_client, headers)

    truck = await async_client.post(
        f"{settings.API_V1_STR}/logistics/trucks",
        json={"transporter_id": tp_id, "registration_number": "KA01TT0001", "capacity_kl": "28.5", "compartments": 3},
        headers=headers,
    )
    assert truck.status_code == 201
    assert truck.json()["compartments"] == 3

    driver = await async_client.post(
        f"{settings.API_V1_STR}/logistics/drivers",
        json={"transporter_id": tp_id, "full_name": "Ravi Kumar", "license_number": "KA0120230001"},
        headers=headers,
    )
    assert driver.status_code == 201
    assert driver.json()["full_name"] == "Ravi Kumar"


@pytest.mark.asyncio
async def test_truck_requires_valid_transporter(async_client: AsyncClient, tid: uuid.UUID):
    email = f"log-badtp-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ALL_LOG_PERMS)
    headers = await _login(async_client, tid, email, pw)

    resp = await async_client.post(
        f"{settings.API_V1_STR}/logistics/trucks",
        json={"transporter_id": str(uuid.uuid4()), "registration_number": "KA01XX9999", "capacity_kl": "20"},
        headers=headers,
    )
    assert resp.status_code == 400


# ── S3-T2: Fleet assignment ───────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_assign_fleet_to_trip(async_client: AsyncClient, tid: uuid.UUID):
    email = f"log-assign-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ALL_LOG_PERMS)
    headers = await _login(async_client, tid, email, pw)
    tp_id = await _make_transporter(async_client, headers)
    truck_id = await _make_truck(async_client, headers, tp_id)
    driver_id = await _make_driver(async_client, headers, tp_id)
    _, trip_id = await _make_trip(async_client, headers)

    resp = await async_client.post(
        f"{settings.API_V1_STR}/logistics/trips/{trip_id}/assign-fleet",
        json={"truck_id": truck_id, "driver_id": driver_id},
        headers=headers,
    )
    assert resp.status_code == 200
    assert resp.json()["truck_id"] == truck_id
    assert resp.json()["driver_id"] == driver_id


@pytest.mark.asyncio
async def test_assign_inactive_truck_rejected(async_client: AsyncClient, tid: uuid.UUID):
    email = f"log-inact-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ALL_LOG_PERMS)
    headers = await _login(async_client, tid, email, pw)
    tp_id = await _make_transporter(async_client, headers)
    truck_id = await _make_truck(async_client, headers, tp_id)
    driver_id = await _make_driver(async_client, headers, tp_id)
    _, trip_id = await _make_trip(async_client, headers)

    # Deactivate truck directly in DB
    async with tenant_session(tid) as session:
        from app.domains.log.models import TankTruck
        truck = await session.get(TankTruck, uuid.UUID(truck_id))
        truck.is_active = False

    resp = await async_client.post(
        f"{settings.API_V1_STR}/logistics/trips/{trip_id}/assign-fleet",
        json={"truck_id": truck_id, "driver_id": driver_id},
        headers=headers,
    )
    assert resp.status_code == 400


# ── S3-T3: Seal verification ──────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_pod_seal_mismatch_requires_notes(async_client: AsyncClient, tid: uuid.UUID):
    email = f"log-seal-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ALL_LOG_PERMS)
    headers = await _login(async_client, tid, email, pw)
    _, trip_id = await _make_trip(async_client, headers)

    resp = await async_client.post(
        f"{settings.API_V1_STR}/logistics/pod",
        json={
            "trip_id": trip_id,
            "dip_reading_kl": 195.0,
            "acknowledged_by": str(uuid.uuid4()),
            "acknowledged_at": datetime.now(timezone.utc).isoformat(),
            "seal_verified": False,
            # no seal_mismatch_notes — must fail
        },
        headers=headers,
    )
    assert resp.status_code == 400


# ── S3-T4: Proof of Delivery ──────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_pod_creates_and_transitions_trip(async_client: AsyncClient, tid: uuid.UUID):
    email = f"log-pod-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ALL_LOG_PERMS)
    headers = await _login(async_client, tid, email, pw)
    _, trip_id = await _make_trip(async_client, headers)

    resp = await async_client.post(
        f"{settings.API_V1_STR}/logistics/pod",
        json={
            "trip_id": trip_id,
            "dip_reading_kl": 198.0,
            "acknowledged_by": str(uuid.uuid4()),
            "acknowledged_at": datetime.now(timezone.utc).isoformat(),
            "seal_verified": True,
        },
        headers=headers,
    )
    assert resp.status_code == 201

    trips = await async_client.get(f"{settings.API_V1_STR}/logistics/trips", headers=headers)
    trip = next(t for t in trips.json() if t["id"] == trip_id)
    assert trip["status"] == "DELIVERED"


@pytest.mark.asyncio
async def test_pod_with_seal_mismatch_notes_accepted(async_client: AsyncClient, tid: uuid.UUID):
    email = f"log-sealok-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ALL_LOG_PERMS)
    headers = await _login(async_client, tid, email, pw)
    _, trip_id = await _make_trip(async_client, headers)

    resp = await async_client.post(
        f"{settings.API_V1_STR}/logistics/pod",
        json={
            "trip_id": trip_id,
            "dip_reading_kl": 190.0,
            "acknowledged_by": str(uuid.uuid4()),
            "acknowledged_at": datetime.now(timezone.utc).isoformat(),
            "seal_verified": False,
            "seal_mismatch_notes": "Seal broken on compartment 2, tamper evident",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    assert resp.json()["seal_verified"] is False


# ── S3-T5: Freight rates and invoices ────────────────────────────────────────

@pytest.mark.asyncio
async def test_freight_rate_and_invoice_lifecycle(async_client: AsyncClient, tid: uuid.UUID):
    email = f"log-freight-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ALL_LOG_PERMS)
    headers = await _login(async_client, tid, email, pw)
    tp_id = await _make_transporter(async_client, headers)

    rate_resp = await async_client.post(
        f"{settings.API_V1_STR}/logistics/freight/rates",
        json={"transporter_id": tp_id, "rate_per_kl": "45.50", "currency": "INR",
              "effective_from": datetime.now(timezone.utc).isoformat()},
        headers=headers,
    )
    assert rate_resp.status_code == 201
    assert float(rate_resp.json()["rate_per_kl"]) == 45.5

    inv_resp = await async_client.post(
        f"{settings.API_V1_STR}/logistics/freight/invoices",
        json={
            "transporter_id": tp_id,
            "invoice_number": f"INV-{uuid.uuid4().hex[:6]}",
            "period_from": "2025-01-01T00:00:00+00:00",
            "period_to": "2025-01-31T23:59:59+00:00",
            "total_kl": "1200.0", "amount": "54600.0", "currency": "INR",
        },
        headers=headers,
    )
    assert inv_resp.status_code == 201
    assert inv_resp.json()["status"] == "PENDING"
    inv_id = inv_resp.json()["id"]

    approve = await async_client.post(
        f"{settings.API_V1_STR}/logistics/freight/invoices/{inv_id}/approve",
        headers=headers,
    )
    assert approve.status_code == 200
    assert approve.json()["status"] == "APPROVED"


@pytest.mark.asyncio
async def test_double_approve_invoice_rejected(async_client: AsyncClient, tid: uuid.UUID):
    email = f"log-frt2-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ALL_LOG_PERMS)
    headers = await _login(async_client, tid, email, pw)
    tp_id = await _make_transporter(async_client, headers)

    inv_resp = await async_client.post(
        f"{settings.API_V1_STR}/logistics/freight/invoices",
        json={"transporter_id": tp_id, "invoice_number": f"INV2-{uuid.uuid4().hex[:6]}",
              "period_from": "2025-02-01T00:00:00+00:00", "period_to": "2025-02-28T23:59:59+00:00",
              "total_kl": "500.0", "amount": "22750.0"},
        headers=headers,
    )
    inv_id = inv_resp.json()["id"]
    await async_client.post(f"{settings.API_V1_STR}/logistics/freight/invoices/{inv_id}/approve", headers=headers)
    resp2 = await async_client.post(f"{settings.API_V1_STR}/logistics/freight/invoices/{inv_id}/approve", headers=headers)
    assert resp2.status_code == 400


# ── S3-T6: Receipt-to-indent linkage ─────────────────────────────────────────

@pytest.mark.asyncio
async def test_fuel_receipt_accepts_indent_and_loading_ids(async_client: AsyncClient, tid: uuid.UUID):
    from app.domains.platform.models import Node, NodeType
    from app.domains.master_data.models import Product, ProductCategory
    from app.domains.station.models import StorageTank

    email = f"log-rcpt-{tid.hex[:6]}@test.com"
    pw = await _seed(tid, email, ["logistics:view", "logistics:manage", "station:receipt:manage"])
    headers = await _login(async_client, tid, email, pw)

    node_id = uuid.uuid4()
    product_id = uuid.uuid4()
    tank_id = uuid.uuid4()
    indent_id = uuid.uuid4()
    loading_id = uuid.uuid4()

    async with tenant_session(tid) as session:
        session.add(Node(id=node_id, tenant_id=tid, name="Station A",
                         code=f"STA-{node_id.hex[:4]}", node_type=NodeType.STATION))
        session.add(Product(id=product_id, tenant_id=tid, name="HSD",
                            code=f"HSD-{product_id.hex[:4]}",
                            category=ProductCategory.HIGH_SPEED_DIESEL,
                            default_uom_code="KL", standard_uom_code="KL"))
        session.add(StorageTank(id=tank_id, tenant_id=tid, node_id=node_id,
                                product_id=product_id, code=f"TK-{tank_id.hex[:4]}",
                                label="Tank 1", capacity_litres=50000))

    resp = await async_client.post(
        f"{settings.API_V1_STR}/stations/{node_id}/receipts",
        json={
            "product_id": str(product_id),
            "receiving_tank_id": str(tank_id),
            "receipt_number": f"RCP-{uuid.uuid4().hex[:6]}",
            "supplier_name": "OMC Depot",
            "ordered_qty": "5000", "delivered_qty": "4980", "received_qty": "4975",
            "uom_code": "L",
            "receipt_date": datetime.now(timezone.utc).isoformat(),
            "indent_id": str(indent_id),
            "loading_id": str(loading_id),
        },
        headers=headers,
    )
    assert resp.status_code == 201
    assert resp.json()["indent_id"] == str(indent_id)
    assert resp.json()["loading_id"] == str(loading_id)
