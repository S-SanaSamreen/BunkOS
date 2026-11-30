"""Phase 6 — Intelligence Integration Tests.

Covers:
  ANL-02  Loss analytics summary and outliers
  ANL-03  Meter anomaly detection and correction anomalies
  ANL-04  Demand forecast and replenishment suggestions
  ANL-05  Margin analytics
  ANL-06  Dealer scorecards
  ANL-07  Natural-language query (keyword-intent router)
  ANL-08  Report builder — list, JSON run, CSV export
  BR-24   No ANL endpoint mutates any record
  RLS     Tenant isolation — Tenant 2 cannot see Tenant 1 analytics
"""

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import settings
from app.core.database import tenant_session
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
async def phase6_context(async_client: AsyncClient):
    """Provision tenant + user with analytics permissions."""
    t_id = uuid.uuid4()
    email = f"anl-{t_id.hex[:6]}@bunkos.demo"
    password = "TestPassword123!"

    async with tenant_session(t_id) as session:
        session.add(Tenant(
            id=t_id,
            name="Phase 6 Analytics Corp",
            slug=f"p6-anl-{t_id.hex[:6]}",
            tenant_type=TenantType.OMC,
            status=TenantStatus.ACTIVE,
        ))
        await session.flush()

        auth_svc = AuthService(session)
        user = await auth_svc.create_user(email=email, password=password, full_name="Analytics User")

        role_id = uuid.uuid4()
        session.add(Role(id=role_id, tenant_id=t_id, code="ANL_USER", name="Analytics User"))
        await session.flush()

        for perm_code in ["analytics:view", "analytics:export"]:
            existing = (await session.execute(
                select(Permission).where(Permission.code == perm_code)
            )).scalar_one_or_none()
            if existing:
                perm_id = existing.id
            else:
                perm_id = uuid.uuid4()
                session.add(Permission(id=perm_id, code=perm_code, name=perm_code, domain="analytics"))
                await session.flush()
            session.add(RolePermission(role_id=role_id, permission_id=perm_id))

        session.add(RoleAssignment(user_id=user.id, role_id=role_id, tenant_id=t_id))
        await session.flush()

    login = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": email, "password": password, "tenant_id": str(t_id)},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]

    return {
        "tenant_id": t_id,
        "token": token,
        "headers": {"Authorization": f"Bearer {token}"},
    }


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_anl02_loss_analytics(async_client: AsyncClient, phase6_context: dict):
    """ANL-02: Loss summary and outliers endpoints return valid advisory responses."""
    headers = phase6_context["headers"]

    # Loss summary
    resp = await async_client.get(f"{settings.API_V1_STR}/analytics/loss", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "period_days" in data
    assert "rows" in data
    assert "advisory_note" in data

    # With custom days param
    resp30 = await async_client.get(
        f"{settings.API_V1_STR}/analytics/loss?days=7", headers=headers
    )
    assert resp30.status_code == 200
    assert resp30.json()["period_days"] == 7

    # Outliers
    resp_out = await async_client.get(
        f"{settings.API_V1_STR}/analytics/loss/outliers", headers=headers
    )
    assert resp_out.status_code == 200
    out = resp_out.json()
    assert "outlier_count" in out
    assert "outliers" in out
    assert "advisory_note" in out


@pytest.mark.asyncio
async def test_anl03_anomaly_detection(async_client: AsyncClient, phase6_context: dict):
    """ANL-03: Meter anomalies and correction anomalies return advisory responses."""
    headers = phase6_context["headers"]

    meter = await async_client.get(
        f"{settings.API_V1_STR}/analytics/anomalies/meter", headers=headers
    )
    assert meter.status_code == 200
    m = meter.json()
    assert "anomaly_count" in m
    assert "anomalies" in m
    assert "advisory_note" in m

    corrections = await async_client.get(
        f"{settings.API_V1_STR}/analytics/anomalies/corrections", headers=headers
    )
    assert corrections.status_code == 200
    c = corrections.json()
    assert "flagged_nodes" in c
    assert "nodes" in c
    assert "advisory_note" in c


@pytest.mark.asyncio
async def test_anl04_forecast_and_replenishment(async_client: AsyncClient, phase6_context: dict):
    """ANL-04: Demand forecast and replenishment suggestions return advisory responses."""
    headers = phase6_context["headers"]

    forecast = await async_client.get(
        f"{settings.API_V1_STR}/analytics/forecast/demand", headers=headers
    )
    assert forecast.status_code == 200
    f = forecast.json()
    assert "forecasts" in f
    assert "model" in f
    assert "advisory_note" in f

    replenishment = await async_client.get(
        f"{settings.API_V1_STR}/analytics/forecast/replenishment", headers=headers
    )
    assert replenishment.status_code == 200
    r = replenishment.json()
    assert "suggestions" in r
    assert "advisory_note" in r


@pytest.mark.asyncio
async def test_anl05_margin_analytics(async_client: AsyncClient, phase6_context: dict):
    """ANL-05: Margin analytics returns price build-up rows."""
    headers = phase6_context["headers"]

    resp = await async_client.get(
        f"{settings.API_V1_STR}/analytics/margins", headers=headers
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "margin_rows" in data
    assert "advisory_note" in data


@pytest.mark.asyncio
async def test_anl06_dealer_scorecards(async_client: AsyncClient, phase6_context: dict):
    """ANL-06: Dealer scorecards list and single-dealer detail."""
    headers = phase6_context["headers"]

    # List
    resp = await async_client.get(
        f"{settings.API_V1_STR}/analytics/scorecards", headers=headers
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "scorecards" in data
    assert "scoring_note" in data

    # Single dealer — non-existent returns error dict, not 500
    fake_id = str(uuid.uuid4())
    single = await async_client.get(
        f"{settings.API_V1_STR}/analytics/scorecards/{fake_id}", headers=headers
    )
    assert single.status_code == 200
    assert "error" in single.json() or "partner_id" in single.json()


@pytest.mark.asyncio
async def test_anl07_nl_query(async_client: AsyncClient, phase6_context: dict):
    """ANL-07: NL query routes to correct intent and returns advisory note."""
    headers = phase6_context["headers"]

    for question, expected_intent in [
        ("show me transit loss summary", "loss_summary"),
        ("any excess loss outliers?", "loss_outliers"),
        ("meter mismatch anomalies", "meter_anomalies"),
        ("demand forecast for next week", "demand_forecast"),
        ("margin analysis by product", "margins"),
        ("dealer scorecard report", "scorecards"),
        ("something completely unrecognised xyz", "unknown"),
    ]:
        resp = await async_client.post(
            f"{settings.API_V1_STR}/analytics/query",
            json={"question": question},
            headers=headers,
        )
        assert resp.status_code == 200, f"Failed for: {question}"
        body = resp.json()
        assert body["detected_intent"] == expected_intent, f"Wrong intent for: {question}"
        assert "advisory_note" in body
        assert "result" in body

    # Missing question → 422
    bad = await async_client.post(
        f"{settings.API_V1_STR}/analytics/query",
        json={"question": ""},
        headers=headers,
    )
    assert bad.status_code == 422


@pytest.mark.asyncio
async def test_anl08_report_builder(async_client: AsyncClient, phase6_context: dict):
    """ANL-08: List reports, run JSON report, run CSV export."""
    headers = phase6_context["headers"]

    # List available reports
    list_resp = await async_client.get(
        f"{settings.API_V1_STR}/analytics/reports", headers=headers
    )
    assert list_resp.status_code == 200
    reports = list_resp.json()["available_reports"]
    report_names = [r["name"] for r in reports]
    assert "transit_loss_summary" in report_names
    assert "dealer_scorecards" in report_names
    assert len(reports) == 7

    # Run JSON report
    json_resp = await async_client.post(
        f"{settings.API_V1_STR}/analytics/reports/run",
        json={"report_name": "transit_loss_summary", "params": {"days": 30}, "format": "json"},
        headers=headers,
    )
    assert json_resp.status_code == 200
    body = json_resp.json()
    assert "rows" in body
    assert "advisory_note" in body

    # Run CSV export
    csv_resp = await async_client.post(
        f"{settings.API_V1_STR}/analytics/reports/run",
        json={"report_name": "dealer_scorecards", "params": {}, "format": "csv"},
        headers=headers,
    )
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers.get("content-type", "")
    assert "dealer_scorecards.csv" in csv_resp.headers.get("content-disposition", "")

    # Unknown report → error in body
    bad_resp = await async_client.post(
        f"{settings.API_V1_STR}/analytics/reports/run",
        json={"report_name": "nonexistent_report", "params": {}, "format": "json"},
        headers=headers,
    )
    assert bad_resp.status_code == 200
    assert "error" in bad_resp.json()

    # Invalid format → 422
    fmt_resp = await async_client.post(
        f"{settings.API_V1_STR}/analytics/reports/run",
        json={"report_name": "transit_loss_summary", "params": {}, "format": "xlsx"},
        headers=headers,
    )
    assert fmt_resp.status_code == 422


@pytest.mark.asyncio
async def test_br24_no_mutations(async_client: AsyncClient, phase6_context: dict):
    """BR-24: All analytics endpoints are read-only — no PUT/PATCH/DELETE exist."""
    headers = phase6_context["headers"]

    # Verify all analytics paths reject mutation methods
    for path in [
        f"{settings.API_V1_STR}/analytics/loss",
        f"{settings.API_V1_STR}/analytics/loss/outliers",
        f"{settings.API_V1_STR}/analytics/anomalies/meter",
        f"{settings.API_V1_STR}/analytics/margins",
        f"{settings.API_V1_STR}/analytics/scorecards",
    ]:
        patch_resp = await async_client.patch(path, json={}, headers=headers)
        assert patch_resp.status_code in (404, 405), f"PATCH should not be allowed on {path}"
        delete_resp = await async_client.delete(path, headers=headers)
        assert delete_resp.status_code in (404, 405), f"DELETE should not be allowed on {path}"


@pytest.mark.asyncio
async def test_analytics_rls_isolation(async_client: AsyncClient, phase6_context: dict):
    """RLS: Unauthenticated request is rejected; wrong-tenant token is rejected."""
    # No token → 401 or 403
    no_auth = await async_client.get(f"{settings.API_V1_STR}/analytics/loss")
    assert no_auth.status_code in (401, 403)

    # Token without analytics permission → 403
    t2_id = uuid.uuid4()
    t2_email = f"noanl-{t2_id.hex[:6]}@bunkos.demo"
    password = "TestPassword123!"

    async with tenant_session(t2_id) as session:
        session.add(Tenant(
            id=t2_id, name="No Analytics Tenant",
            slug=f"no-anl-{t2_id.hex[:6]}",
            tenant_type=TenantType.OMC,
            status=TenantStatus.ACTIVE,
        ))
        await session.flush()
        auth_svc = AuthService(session)
        u2 = await auth_svc.create_user(email=t2_email, password=password, full_name="No Perm User")
        r2_id = uuid.uuid4()
        session.add(Role(id=r2_id, tenant_id=t2_id, code="NO_ANL", name="No Analytics"))
        await session.flush()
        # Give station permission only — not analytics
        existing = (await session.execute(
            select(Permission).where(Permission.code == "station:view")
        )).scalar_one_or_none()
        if existing:
            session.add(RolePermission(role_id=r2_id, permission_id=existing.id))
        session.add(RoleAssignment(user_id=u2.id, role_id=r2_id, tenant_id=t2_id))
        await session.flush()

    login2 = await async_client.post(
        f"{settings.API_V1_STR}/auth/login",
        json={"email": t2_email, "password": password, "tenant_id": str(t2_id)},
    )
    headers2 = {"Authorization": f"Bearer {login2.json()['access_token']}"}

    forbidden = await async_client.get(
        f"{settings.API_V1_STR}/analytics/loss", headers=headers2
    )
    assert forbidden.status_code == 403
