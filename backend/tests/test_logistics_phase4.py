"""Phase 4 Supply & Logistics Integration and API Tests."""

from datetime import datetime, timezone
import uuid

from httpx import AsyncClient
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.database import tenant_session
from app.domains.log.models import LoadingStatus, TripStatus, TransferOutcome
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
async def phase4_context(async_client: AsyncClient):
    """Provision tenant, nodes (terminal & station), product, user, permissions, and auth token."""
    t_id = uuid.uuid4()
    terminal_node_id = uuid.uuid4()
    station_node_id = uuid.uuid4()
    product_id = uuid.uuid4()
    email = f"logistics-{t_id.hex[:6]}@bunkos.demo"
    password = "TestPassword123!"

    async with tenant_session(t_id) as session:
        session.add(
            Tenant(
                id=t_id,
                name="Phase 4 Logistics Corp",
                slug=f"p4-corp-{t_id.hex[:6]}",
                tenant_type=TenantType.OMC,
                status=TenantStatus.ACTIVE,
            )
        )
        await session.flush()

        ent_id = uuid.uuid4()
        bu_id = uuid.uuid4()
        le_id = uuid.uuid4()
        reg_id = uuid.uuid4()

        session.add(Enterprise(id=ent_id, tenant_id=t_id, name="P4 Logistics Enterprise", code=f"E4-{t_id.hex[:4]}"))
        await session.flush()
        session.add(BusinessUnit(id=bu_id, tenant_id=t_id, enterprise_id=ent_id, name="P4 Supply BU", code=f"B4-{t_id.hex[:4]}"))
        await session.flush()
        session.add(LegalEntity(id=le_id, tenant_id=t_id, business_unit_id=bu_id, name="P4 Supply Legal Entity"))
        await session.flush()
        session.add(Region(id=reg_id, tenant_id=t_id, legal_entity_id=le_id, name="North Logistics Zone", code=f"NZ-{t_id.hex[:4]}"))
        await session.flush()

        # Terminal and Station nodes
        session.add(
            Node(
                id=terminal_node_id,
                tenant_id=t_id,
                region_id=reg_id,
                name="Central Coastal Supply Terminal",
                code=f"TRM-{terminal_node_id.hex[:6]}",
                node_type=NodeType.TERMINAL,
            )
        )
        session.add(
            Node(
                id=station_node_id,
                tenant_id=t_id,
                region_id=reg_id,
                name="Highway Retail Station 101",
                code=f"STN-{station_node_id.hex[:6]}",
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

        # Auth and permissions
        auth_svc = AuthService(session)
        user = await auth_svc.create_user(email=email, password=password, full_name="Logistics Dispatcher")
        role_id = uuid.uuid4()
        session.add(Role(id=role_id, tenant_id=t_id, code="LOG_MGR", name="Logistics Manager"))
        await session.flush()

        required_perms = [
            "logistics:view",
            "logistics:manage",
            "logistics:dispatch",
            "logistics:trip",
            "logistics:receive",
        ]
        for perm_code in required_perms:
            existing = (await session.execute(select(Permission).where(Permission.code == perm_code))).scalar_one_or_none()
            if existing:
                perm_id = existing.id
            else:
                perm_id = uuid.uuid4()
                session.add(Permission(id=perm_id, code=perm_code, name=perm_code, domain="logistics"))
                await session.flush()
            session.add(RolePermission(role_id=role_id, permission_id=perm_id))

        session.add(RoleAssignment(user_id=user.id, role_id=role_id, tenant_id=t_id))
        await session.flush()

    # Login to obtain JWT
    login_resp = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(t_id)},
    )
    assert login_resp.status_code == 200, login_resp.text
    token = login_resp.json()["access_token"]

    return {
        "tenant_id": t_id,
        "token": token,
        "headers": {"Authorization": f"Bearer {token}"},
        "terminal_node_id": terminal_node_id,
        "station_node_id": station_node_id,
        "product_id": product_id,
    }


@pytest.mark.asyncio
async def test_terminal_loading_lifecycle(async_client: AsyncClient, phase4_context: dict):
    headers = phase4_context["headers"]
    term_id = str(phase4_context["terminal_node_id"])
    prod_id = str(phase4_context["product_id"])

    # 1. Create a terminal loading record
    loading_payload = {
        "loading_number": f"LD-{uuid.uuid4().hex[:6]}",
        "terminal_node_id": term_id,
        "product_id": prod_id,
        "loaded_qty_kl": 24.5,
        "density_at_loading": 0.8325,
        "vehicle_number": "KA-01-EQ-9876",
        "driver_name": "Satish Sharma",
        "driver_license": "DL-KA01-2020-00123",
        "loading_date": datetime.now(timezone.utc).isoformat(),
        "seal_number": "SEAL-A10982",
    }
    create_res = await async_client.post(
        f"{settings.API_V1_STR}/logistics/loadings",
        json=loading_payload,
        headers=headers,
    )
    assert create_res.status_code == 201, create_res.text
    loading_data = create_res.json()
    assert loading_data["loading_number"] == loading_payload["loading_number"]
    assert loading_data["status"] == "PENDING"
    loading_id = loading_data["id"]

    # 2. List loadings
    list_res = await async_client.get(
        f"{settings.API_V1_STR}/logistics/loadings",
        headers=headers,
    )
    assert list_res.status_code == 200
    assert any(item["id"] == loading_id for item in list_res.json())

    # 3. Update status to IN_PROGRESS and then COMPLETED
    patch_res = await async_client.patch(
        f"{settings.API_V1_STR}/logistics/loadings/{loading_id}/status?status_val=COMPLETED",
        headers=headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "COMPLETED"


@pytest.mark.asyncio
async def test_tanker_trip_lifecycle_and_dispatch(async_client: AsyncClient, phase4_context: dict):
    headers = phase4_context["headers"]
    term_id = str(phase4_context["terminal_node_id"])
    stn_id = str(phase4_context["station_node_id"])
    prod_id = str(phase4_context["product_id"])

    # First create a loading
    loading_res = await async_client.post(
        f"{settings.API_V1_STR}/logistics/loadings",
        json={
            "loading_number": f"LD-{uuid.uuid4().hex[:6]}",
            "terminal_node_id": term_id,
            "product_id": prod_id,
            "loaded_qty_kl": 20.0,
            "density_at_loading": 0.8350,
            "vehicle_number": "MH-12-AB-5555",
            "driver_name": "Anil Verma",
            "loading_date": datetime.now(timezone.utc).isoformat(),
        },
        headers=headers,
    )
    assert loading_res.status_code == 201
    loading_id = loading_res.json()["id"]

    # 1. Create Trip Order
    trip_payload = {
        "trip_number": f"TRIP-{uuid.uuid4().hex[:6]}",
        "loading_id": loading_id,
        "destination_node_id": stn_id,
        "planned_qty_kl": 20.0,
        "origin_location": "Coastal Terminal Gate 4",
        "destination_location": "Station 101 NH-44",
        "estimated_arrival": datetime.now(timezone.utc).isoformat(),
    }
    trip_res = await async_client.post(
        f"{settings.API_V1_STR}/logistics/trips",
        json=trip_payload,
        headers=headers,
    )
    assert trip_res.status_code == 201, trip_res.text
    trip_data = trip_res.json()
    assert trip_data["status"] == "PLANNED"
    trip_id = trip_data["id"]

    # 2. Dispatch Trip
    dispatch_res = await async_client.post(
        f"{settings.API_V1_STR}/logistics/trips/{trip_id}/dispatch",
        json={
            "dispatched_qty_kl": 20.0,
            "actual_departure": datetime.now(timezone.utc).isoformat(),
            "dispatch_notes": "Departed terminal gantry bay 2 on schedule.",
        },
        headers=headers,
    )
    assert dispatch_res.status_code == 200, dispatch_res.text
    assert dispatch_res.json()["status"] == "DISPATCHED"

    # 3. Transition to IN_TRANSIT
    status_res = await async_client.patch(
        f"{settings.API_V1_STR}/logistics/trips/{trip_id}/status",
        json={"status": "IN_TRANSIT"},
        headers=headers,
    )
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "IN_TRANSIT"


@pytest.mark.asyncio
async def test_custody_transfer_and_transit_loss_reconciliation(async_client: AsyncClient, phase4_context: dict):
    headers = phase4_context["headers"]
    term_id = str(phase4_context["terminal_node_id"])
    stn_id = str(phase4_context["station_node_id"])
    prod_id = str(phase4_context["product_id"])

    # 1. Setup loading and dispatched trip (20.0 KL loaded)
    loading_res = await async_client.post(
        f"{settings.API_V1_STR}/logistics/loadings",
        json={
            "loading_number": f"LD-{uuid.uuid4().hex[:6]}",
            "terminal_node_id": term_id,
            "product_id": prod_id,
            "loaded_qty_kl": 20.0,
            "density_at_loading": 0.8350,
            "vehicle_number": "KA-04-TR-1122",
            "driver_name": "Vikram Singh",
            "loading_date": datetime.now(timezone.utc).isoformat(),
        },
        headers=headers,
    )
    loading_id = loading_res.json()["id"]

    trip_res = await async_client.post(
        f"{settings.API_V1_STR}/logistics/trips",
        json={
            "trip_number": f"TRIP-{uuid.uuid4().hex[:6]}",
            "loading_id": loading_id,
            "destination_node_id": stn_id,
            "planned_qty_kl": 20.0,
        },
        headers=headers,
    )
    trip_id = trip_res.json()["id"]
    await async_client.post(
        f"{settings.API_V1_STR}/logistics/trips/{trip_id}/dispatch",
        json={"dispatched_qty_kl": 20.0, "actual_departure": datetime.now(timezone.utc).isoformat()},
        headers=headers,
    )

    # 2. Custody transfer at station: 19.96 KL received (0.04 KL loss = 0.20%, within 0.5% allowable)
    custody_payload = {
        "transfer_number": f"TRF-{uuid.uuid4().hex[:6]}",
        "trip_id": trip_id,
        "receiving_node_id": stn_id,
        "received_qty_kl": 19.96,
        "density_at_receipt": 0.8348,
        "temperature_celsius": 29.5,
        "outcome": "ACCEPTED",
        "received_by": str(uuid.uuid4()),
        "transfer_date": datetime.now(timezone.utc).isoformat(),
        "seal_intact": True,
    }
    custody_res = await async_client.post(
        f"{settings.API_V1_STR}/logistics/custody",
        json=custody_payload,
        headers=headers,
    )
    assert custody_res.status_code == 201, custody_res.text
    custody_data = custody_res.json()
    assert custody_data["outcome"] == "ACCEPTED"

    # Verify transit loss was recorded and within allowable limit
    losses_res = await async_client.get(
        f"{settings.API_V1_STR}/logistics/transit-losses",
        headers=headers,
    )
    assert losses_res.status_code == 200
    matching_loss = next((l for l in losses_res.json() if l["custody_id"] == custody_data["id"]), None)
    assert matching_loss is not None
    assert matching_loss["loss_qty_kl"] == 0.04
    assert matching_loss["is_excess"] is False

    # Verify trip was transitioned to DELIVERED
    trips_res = await async_client.get(f"{settings.API_V1_STR}/logistics/trips", headers=headers)
    delivered_trip = next((t for t in trips_res.json() if t["id"] == trip_id), None)
    assert delivered_trip is not None
    assert delivered_trip["status"] == "DELIVERED"


@pytest.mark.asyncio
async def test_excess_transit_loss_and_investigation_notes(async_client: AsyncClient, phase4_context: dict):
    headers = phase4_context["headers"]
    term_id = str(phase4_context["terminal_node_id"])
    stn_id = str(phase4_context["station_node_id"])
    prod_id = str(phase4_context["product_id"])

    # Dispatched 20.0 KL
    loading_res = await async_client.post(
        f"{settings.API_V1_STR}/logistics/loadings",
        json={
            "loading_number": f"LD-{uuid.uuid4().hex[:6]}",
            "terminal_node_id": term_id,
            "product_id": prod_id,
            "loaded_qty_kl": 20.0,
            "vehicle_number": "KA-01-XX-9999",
            "driver_name": "Deepak Rao",
            "loading_date": datetime.now(timezone.utc).isoformat(),
        },
        headers=headers,
    )
    trip_res = await async_client.post(
        f"{settings.API_V1_STR}/logistics/trips",
        json={
            "trip_number": f"TRIP-{uuid.uuid4().hex[:6]}",
            "loading_id": loading_res.json()["id"],
            "destination_node_id": stn_id,
            "planned_qty_kl": 20.0,
        },
        headers=headers,
    )
    trip_id = trip_res.json()["id"]
    await async_client.post(
        f"{settings.API_V1_STR}/logistics/trips/{trip_id}/dispatch",
        json={"dispatched_qty_kl": 20.0},
        headers=headers,
    )

    # Received 19.70 KL -> 0.30 KL loss = 1.5% loss (exceeds allowable 0.5%)
    custody_res = await async_client.post(
        f"{settings.API_V1_STR}/logistics/custody",
        json={
            "transfer_number": f"TRF-{uuid.uuid4().hex[:6]}",
            "trip_id": trip_id,
            "receiving_node_id": stn_id,
            "received_qty_kl": 19.70,
            "received_by": str(uuid.uuid4()),
            "transfer_date": datetime.now(timezone.utc).isoformat(),
            "seal_intact": False,
        },
        headers=headers,
    )
    assert custody_res.status_code == 201
    custody_id = custody_res.json()["id"]

    losses_res = await async_client.get(f"{settings.API_V1_STR}/logistics/transit-losses", headers=headers)
    matching_loss = next(l for l in losses_res.json() if l["custody_id"] == custody_id)
    assert matching_loss["is_excess"] is True
    loss_id = matching_loss["id"]

    # Update investigation notes
    notes_res = await async_client.patch(
        f"{settings.API_V1_STR}/logistics/transit-losses/{loss_id}/notes",
        json={"investigation_notes": "Seal tampered. Carrier liability claim raised against transporter."},
        headers=headers,
    )
    assert notes_res.status_code == 200
    assert "Carrier liability" in notes_res.json()["investigation_notes"]


@pytest.mark.asyncio
async def test_logistics_multi_tenant_rls_isolation(async_client: AsyncClient, phase4_context: dict):
    # Tenant 1 created a loading
    headers1 = phase4_context["headers"]
    term_id = str(phase4_context["terminal_node_id"])
    prod_id = str(phase4_context["product_id"])

    loading_res = await async_client.post(
        f"{settings.API_V1_STR}/logistics/loadings",
        json={
            "loading_number": f"LD-{uuid.uuid4().hex[:6]}",
            "terminal_node_id": term_id,
            "product_id": prod_id,
            "loaded_qty_kl": 18.0,
            "vehicle_number": "DL-10-AA-0001",
            "driver_name": "Rajesh Kumar",
            "loading_date": datetime.now(timezone.utc).isoformat(),
        },
        headers=headers1,
    )
    assert loading_res.status_code == 201
    t1_loading_id = loading_res.json()["id"]

    # Provision Tenant 2
    t2_id = uuid.uuid4()
    t2_email = f"t2-logistics-{t2_id.hex[:6]}@bunkos.demo"
    password = "TestPassword123!"

    async with tenant_session(t2_id) as session:
        session.add(Tenant(id=t2_id, name="Tenant 2 Logistics", slug=f"t2-{t2_id.hex[:6]}", tenant_type=TenantType.OMC, status=TenantStatus.ACTIVE))
        await session.flush()
        auth_svc = AuthService(session)
        u2 = await auth_svc.create_user(email=t2_email, password=password, full_name="Tenant 2 Dispatcher")
        r2_id = uuid.uuid4()
        session.add(Role(id=r2_id, tenant_id=t2_id, code="LOG_MGR2", name="T2 Manager"))
        await session.flush()
        perm = (await session.execute(select(Permission).where(Permission.code == "logistics:view"))).scalar_one()
        session.add(RolePermission(role_id=r2_id, permission_id=perm.id))
        session.add(RoleAssignment(user_id=u2.id, role_id=r2_id, tenant_id=t2_id))
        await session.flush()

    login2_res = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": t2_email, "password": password, "tenant_id": str(t2_id)},
    )
    assert login2_res.status_code == 200
    headers2 = {"Authorization": f"Bearer {login2_res.json()['access_token']}"}

    # Tenant 2 cannot see Tenant 1's loadings
    t2_loadings = await async_client.get(f"{settings.API_V1_STR}/logistics/loadings", headers=headers2)
    assert t2_loadings.status_code == 200
    assert not any(item["id"] == t1_loading_id for item in t2_loadings.json())
