"""Phase 5 Refinery & Trade Integration Tests.

Covers:
  CRD — Crude cargo lifecycle (nomination → discharged, outturn loss)
  REF — Refinery run creation, completion, mass balance variance
  REF — Product batch quality gate (BR-13: blocked until approved)
  TRD — Trade deal creation and confirmation
  TRD — Customs entry filing and clearance (BR-21)
  TRC — Batch genealogy forward/backward trace (AC-08)
  TRC — Hold/recall propagation (TRC-03)
  RLS — Multi-tenant isolation
"""

import uuid
from datetime import date, datetime, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import settings
from app.core.database import tenant_session
from app.domains.master_data.models import Product, ProductCategory
from app.domains.platform.auth_service import AuthService
from app.domains.platform.models import (
    Permission,
    Role,
    RoleAssignment,
    RolePermission,
    Tenant,
    TenantStatus,
    TenantType,
)


# ── Fixture ───────────────────────────────────────────────────────────────────

@pytest.fixture
async def phase5_context(async_client: AsyncClient):
    """Provision tenant, product, user with refinery permissions, and auth token."""
    t_id = uuid.uuid4()
    product_id = uuid.uuid4()
    email = f"refinery-{t_id.hex[:6]}@bunkos.demo"
    password = "TestPassword123!"

    async with tenant_session(t_id) as session:
        session.add(Tenant(
            id=t_id,
            name="Phase 5 Refinery Corp",
            slug=f"p5-ref-{t_id.hex[:6]}",
            tenant_type=TenantType.OMC,
            status=TenantStatus.ACTIVE,
        ))
        await session.flush()

        session.add(Product(
            id=product_id,
            tenant_id=t_id,
            code=f"HSD-{product_id.hex[:6]}",
            name="High Speed Diesel",
            category=ProductCategory.HIGH_SPEED_DIESEL,
            default_uom_code="MT",
            standard_uom_code="MT",
        ))
        await session.flush()

        auth_svc = AuthService(session)
        user = await auth_svc.create_user(email=email, password=password, full_name="Refinery Manager")
        role_id = uuid.uuid4()
        session.add(Role(id=role_id, tenant_id=t_id, code="REF_MGR", name="Refinery Manager"))
        await session.flush()

        for perm_code in ["refinery:view", "refinery:manage"]:
            existing = (await session.execute(
                select(Permission).where(Permission.code == perm_code)
            )).scalar_one_or_none()
            if existing:
                perm_id = existing.id
            else:
                perm_id = uuid.uuid4()
                session.add(Permission(id=perm_id, code=perm_code, name=perm_code, domain="refinery"))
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
        "token": token,
        "headers": {"Authorization": f"Bearer {token}"},
        "product_id": product_id,
    }


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_crude_cargo_lifecycle(async_client: AsyncClient, phase5_context: dict):
    """CRD: Create cargo, track status through to DISCHARGED, verify outturn loss (CRD-03, CRD-06)."""
    headers = phase5_context["headers"]

    # Create cargo
    cargo_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/cargoes",
        json={
            "cargo_number": f"CRG-{uuid.uuid4().hex[:6]}",
            "crude_grade": "Arabian Light",
            "vessel_name": "MT Sunrise",
            "voyage_number": "V-2026-001",
            "load_port": "Ras Tanura",
            "discharge_port": "Paradip",
            "bl_quantity_mt": "100000.0000",
            "bl_quantity_bbl": "730000.0000",
            "api_gravity": "33.400",
            "sulphur_pct": "1.8000",
            "laycan_start": "2026-11-01",
            "laycan_end": "2026-11-05",
        },
        headers=headers,
    )
    assert cargo_resp.status_code == 201, cargo_resp.text
    cargo = cargo_resp.json()
    assert cargo["status"] == "NOMINATED"
    assert cargo["crude_grade"] == "Arabian Light"
    cargo_id = cargo["id"]

    # Advance to LOADED
    status_resp = await async_client.patch(
        f"{settings.API_V1_STR}/refinery/cargoes/{cargo_id}/status",
        json={"status": "LOADED"},
        headers=headers,
    )
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "LOADED"

    # Discharge with shore receipt — verify outturn loss is computed
    discharge_resp = await async_client.patch(
        f"{settings.API_V1_STR}/refinery/cargoes/{cargo_id}/status",
        json={
            "status": "DISCHARGED",
            "shore_received_mt": "99750.0000",
            "discharge_date": "2026-11-20",
        },
        headers=headers,
    )
    assert discharge_resp.status_code == 200
    discharged = discharge_resp.json()
    assert discharged["status"] == "DISCHARGED"
    assert discharged["shore_received_mt"] == "99750.0000"
    # outturn_loss = 100000 - 99750 = 250 MT
    assert float(discharged["outturn_loss_mt"]) == pytest.approx(250.0, abs=0.01)

    # List cargoes
    list_resp = await async_client.get(f"{settings.API_V1_STR}/refinery/cargoes", headers=headers)
    assert list_resp.status_code == 200
    assert any(c["id"] == cargo_id for c in list_resp.json())


@pytest.mark.asyncio
async def test_refinery_run_and_mass_balance(async_client: AsyncClient, phase5_context: dict):
    """REF: Create run, complete with yields, verify mass balance variance (REF-02, REF-03, REF-05)."""
    headers = phase5_context["headers"]

    run_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/runs",
        json={
            "run_number": f"RUN-{uuid.uuid4().hex[:6]}",
            "crude_grade": "Arabian Light",
            "crude_charged_mt": "50000.0000",
            "run_start": datetime.now(timezone.utc).isoformat(),
        },
        headers=headers,
    )
    assert run_resp.status_code == 201, run_resp.text
    run = run_resp.json()
    assert run["status"] == "IN_PROGRESS"
    run_id = run["id"]

    # Complete run with yields
    complete_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/runs/{run_id}/complete",
        json={
            "run_end": datetime.now(timezone.utc).isoformat(),
            "yield_petrol_mt": "10000.0000",
            "yield_diesel_mt": "22000.0000",
            "yield_atf_mt": "5000.0000",
            "yield_lpg_mt": "3000.0000",
            "yield_fuel_oil_mt": "7000.0000",
            "yield_other_mt": "1500.0000",
            "fuel_and_loss_mt": "1200.0000",
        },
        headers=headers,
    )
    assert complete_resp.status_code == 200, complete_resp.text
    completed = complete_resp.json()
    assert completed["status"] == "COMPLETED"
    # mass_balance_variance = 50000 - (10000+22000+5000+3000+7000+1500) - 1200 = 300
    assert float(completed["mass_balance_variance_mt"]) == pytest.approx(300.0, abs=0.01)

    # Cannot complete again
    retry_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/runs/{run_id}/complete",
        json={"run_end": datetime.now(timezone.utc).isoformat()},
        headers=headers,
    )
    assert retry_resp.status_code == 422


@pytest.mark.asyncio
async def test_product_batch_quality_gate(async_client: AsyncClient, phase5_context: dict):
    """REF/TRC: Batch starts PENDING, quality decision approves or holds it (BR-13, REF-09)."""
    headers = phase5_context["headers"]
    product_id = str(phase5_context["product_id"])

    batch_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/batches",
        json={
            "batch_number": f"BATCH-{uuid.uuid4().hex[:6]}",
            "product_id": product_id,
            "quantity_mt": "22000.0000",
            "quantity_kl": "25000.0000",
            "density_at_15c": "0.840000",
            "production_date": "2026-11-20",
        },
        headers=headers,
    )
    assert batch_resp.status_code == 201, batch_resp.text
    batch = batch_resp.json()
    assert batch["quality_status"] == "PENDING"
    batch_id = batch["id"]

    # Put on hold first
    hold_resp = await async_client.patch(
        f"{settings.API_V1_STR}/refinery/batches/{batch_id}/quality",
        json={"quality_status": "ON_HOLD", "hold_reason": "Sulphur content above spec — awaiting re-test"},
        headers=headers,
    )
    assert hold_resp.status_code == 200
    assert hold_resp.json()["quality_status"] == "ON_HOLD"
    assert hold_resp.json()["hold_reason"] is not None

    # Approve after re-test
    approve_resp = await async_client.patch(
        f"{settings.API_V1_STR}/refinery/batches/{batch_id}/quality",
        json={"quality_status": "APPROVED", "lab_result_summary": "All parameters within spec. Sulphur 0.0048%."},
        headers=headers,
    )
    assert approve_resp.status_code == 200
    approved = approve_resp.json()
    assert approved["quality_status"] == "APPROVED"
    assert approved["released_at"] is not None
    assert approved["hold_reason"] is None


@pytest.mark.asyncio
async def test_trade_deal_and_customs_lifecycle(async_client: AsyncClient, phase5_context: dict):
    """TRD: Create deal, confirm it, file customs entry, clear it (TRD-01, TRD-03, BR-21)."""
    headers = phase5_context["headers"]
    product_id = str(phase5_context["product_id"])

    # Create trade deal
    deal_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/deals",
        json={
            "deal_number": f"DEAL-{uuid.uuid4().hex[:6]}",
            "deal_type": "PURCHASE",
            "counterparty_name": "Saudi Aramco Trading",
            "product_id": product_id,
            "quantity_mt": "100000.0000",
            "quantity_tolerance_pct": "5.0000",
            "price_basis": "Platts Dubai",
            "incoterms": "CIF",
            "currency": "USD",
            "unit_price": "85.5000",
            "delivery_window_start": "2026-11-01",
            "delivery_window_end": "2026-11-30",
        },
        headers=headers,
    )
    assert deal_resp.status_code == 201, deal_resp.text
    deal = deal_resp.json()
    assert deal["status"] == "OPEN"
    deal_id = deal["id"]

    # Confirm deal
    confirm_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/deals/{deal_id}/confirm",
        headers=headers,
    )
    assert confirm_resp.status_code == 200
    assert confirm_resp.json()["status"] == "CONFIRMED"

    # Cannot confirm again
    retry_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/deals/{deal_id}/confirm",
        headers=headers,
    )
    assert retry_resp.status_code == 422

    # File customs entry
    customs_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/customs",
        json={
            "entry_number": f"BOE-{uuid.uuid4().hex[:6]}",
            "deal_id": deal_id,
            "entry_type": "IMPORT",
            "declared_quantity_mt": "100000.0000",
            "declared_value": "8550000.0000",
            "currency": "USD",
            "duty_amount": "427500.0000",
            "port_of_entry": "Paradip",
            "filing_date": "2026-11-18",
        },
        headers=headers,
    )
    assert customs_resp.status_code == 201, customs_resp.text
    customs = customs_resp.json()
    assert customs["status"] == "FILED"
    entry_id = customs["id"]

    # Clear customs
    clear_resp = await async_client.patch(
        f"{settings.API_V1_STR}/refinery/customs/{entry_id}/status",
        json={"status": "CLEARED", "clearance_date": "2026-11-20"},
        headers=headers,
    )
    assert clear_resp.status_code == 200
    assert clear_resp.json()["status"] == "CLEARED"
    assert clear_resp.json()["clearance_date"] == "2026-11-20"

    # List customs filtered by deal
    list_resp = await async_client.get(
        f"{settings.API_V1_STR}/refinery/customs?deal_id={deal_id}",
        headers=headers,
    )
    assert list_resp.status_code == 200
    assert any(c["id"] == entry_id for c in list_resp.json())


@pytest.mark.asyncio
async def test_batch_genealogy_forward_backward_trace(async_client: AsyncClient, phase5_context: dict):
    """TRC: Create genealogy link, verify forward and backward trace (TRC-01, TRC-02, AC-08)."""
    headers = phase5_context["headers"]
    product_id = str(phase5_context["product_id"])

    # Create cargo and batch
    cargo_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/cargoes",
        json={
            "cargo_number": f"CRG-TRC-{uuid.uuid4().hex[:6]}",
            "crude_grade": "Basra Light",
            "bl_quantity_mt": "80000.0000",
        },
        headers=headers,
    )
    cargo_id = cargo_resp.json()["id"]

    batch_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/batches",
        json={
            "batch_number": f"BATCH-TRC-{uuid.uuid4().hex[:6]}",
            "product_id": product_id,
            "quantity_mt": "18000.0000",
            "production_date": "2026-11-21",
        },
        headers=headers,
    )
    batch_id = batch_resp.json()["id"]

    # Create genealogy link
    link_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/genealogy",
        json={
            "batch_id": batch_id,
            "cargo_id": cargo_id,
            "blend_proportion_pct": "100.0000",
            "blend_confidence": "HIGH",
        },
        headers=headers,
    )
    assert link_resp.status_code == 201, link_resp.text
    link = link_resp.json()
    assert link["cargo_id"] == cargo_id
    assert link["blend_confidence"] == "HIGH"

    # Backward trace: batch → cargo
    backward_resp = await async_client.get(
        f"{settings.API_V1_STR}/refinery/genealogy/backward/{batch_id}",
        headers=headers,
    )
    assert backward_resp.status_code == 200
    backward = backward_resp.json()
    assert len(backward) >= 1
    assert any(l["cargo_id"] == cargo_id for l in backward)

    # Forward trace: cargo → batch
    forward_resp = await async_client.get(
        f"{settings.API_V1_STR}/refinery/genealogy/forward/{cargo_id}",
        headers=headers,
    )
    assert forward_resp.status_code == 200
    forward = forward_resp.json()
    assert any(l["batch_id"] == batch_id for l in forward)


@pytest.mark.asyncio
async def test_batch_hold_recall_propagation(async_client: AsyncClient, phase5_context: dict):
    """TRC: Raising a hold flags all genealogy links for the batch (TRC-03)."""
    headers = phase5_context["headers"]
    product_id = str(phase5_context["product_id"])

    batch_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/batches",
        json={
            "batch_number": f"BATCH-HOLD-{uuid.uuid4().hex[:6]}",
            "product_id": product_id,
            "quantity_mt": "5000.0000",
            "production_date": "2026-11-22",
        },
        headers=headers,
    )
    batch_id = batch_resp.json()["id"]

    # Create a genealogy link first
    await async_client.post(
        f"{settings.API_V1_STR}/refinery/genealogy",
        json={"batch_id": batch_id},
        headers=headers,
    )

    # Raise hold
    hold_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/batches/{batch_id}/hold",
        json={"hold_reason": "Adulteration complaint received — quality investigation initiated"},
        headers=headers,
    )
    assert hold_resp.status_code == 200
    flagged_links = hold_resp.json()
    assert all(link["is_on_hold"] is True for link in flagged_links)
    assert all("Adulteration" in link["hold_reason"] for link in flagged_links)

    # Verify batch quality_status is ON_HOLD
    batches_resp = await async_client.get(f"{settings.API_V1_STR}/refinery/batches", headers=headers)
    held_batch = next(b for b in batches_resp.json() if b["id"] == batch_id)
    assert held_batch["quality_status"] == "ON_HOLD"


@pytest.mark.asyncio
async def test_refinery_multi_tenant_rls_isolation(async_client: AsyncClient, phase5_context: dict):
    """RLS: Tenant 2 cannot see Tenant 1's cargoes."""
    headers1 = phase5_context["headers"]

    # Tenant 1 creates a cargo
    cargo_resp = await async_client.post(
        f"{settings.API_V1_STR}/refinery/cargoes",
        json={
            "cargo_number": f"CRG-RLS-{uuid.uuid4().hex[:6]}",
            "crude_grade": "Kuwait Export",
            "bl_quantity_mt": "60000.0000",
        },
        headers=headers1,
    )
    assert cargo_resp.status_code == 201
    t1_cargo_id = cargo_resp.json()["id"]

    # Provision Tenant 2
    t2_id = uuid.uuid4()
    t2_email = f"t2-ref-{t2_id.hex[:6]}@bunkos.demo"
    password = "TestPassword123!"

    async with tenant_session(t2_id) as session:
        session.add(Tenant(
            id=t2_id, name="Tenant 2 Refinery",
            slug=f"t2-ref-{t2_id.hex[:6]}",
            tenant_type=TenantType.OMC,
            status=TenantStatus.ACTIVE,
        ))
        await session.flush()
        auth_svc = AuthService(session)
        u2 = await auth_svc.create_user(email=t2_email, password=password, full_name="T2 Refinery User")
        r2_id = uuid.uuid4()
        session.add(Role(id=r2_id, tenant_id=t2_id, code="REF_VIEW2", name="T2 Refinery Viewer"))
        await session.flush()
        perm = (await session.execute(
            select(Permission).where(Permission.code == "refinery:view")
        )).scalar_one()
        session.add(RolePermission(role_id=r2_id, permission_id=perm.id))
        session.add(RoleAssignment(user_id=u2.id, role_id=r2_id, tenant_id=t2_id))
        await session.flush()

    login2 = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": t2_email, "password": password, "tenant_id": str(t2_id)},
    )
    headers2 = {"Authorization": f"Bearer {login2.json()['access_token']}"}

    t2_cargoes = await async_client.get(f"{settings.API_V1_STR}/refinery/cargoes", headers=headers2)
    assert t2_cargoes.status_code == 200
    assert not any(c["id"] == t1_cargo_id for c in t2_cargoes.json())
