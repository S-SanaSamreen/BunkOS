"""Phase 6 — Intelligence analytics router.

All endpoints are READ-ONLY (GET / POST-query).
No endpoint mutates any record (BR-24).
Tenant isolation enforced via tenant_session() in every service call.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from app.core.database import tenant_session
from app.core.dependencies import TupleSessionContext, require_permission
from app.domains.anl import services

router = APIRouter(prefix="/analytics", tags=["Analytics — Phase 6"])

_view = Depends(require_permission("analytics:view"))
_export = Depends(require_permission("analytics:export"))


# ── ANL-02: Loss Analytics ────────────────────────────────────────────────────

@router.get("/loss")
async def loss_summary(
    days: int = Query(default=30, ge=1, le=365),
    ctx: Annotated[TupleSessionContext, _view] = None,
):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.get_loss_summary(session, days=days)


@router.get("/loss/outliers")
async def loss_outliers(ctx: Annotated[TupleSessionContext, _view] = None):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.get_loss_outliers(session)


# ── ANL-03: Anomaly Detection ─────────────────────────────────────────────────

@router.get("/anomalies/meter")
async def meter_anomalies(ctx: Annotated[TupleSessionContext, _view] = None):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.get_meter_anomalies(session)


@router.get("/anomalies/corrections")
async def correction_anomalies(ctx: Annotated[TupleSessionContext, _view] = None):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.get_correction_anomalies(session)


# ── ANL-04: Demand Forecast & Replenishment ───────────────────────────────────

@router.get("/forecast/demand")
async def demand_forecast(
    node_id: str | None = Query(default=None),
    ctx: Annotated[TupleSessionContext, _view] = None,
):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.get_demand_forecast(session, node_id=node_id)


@router.get("/forecast/replenishment")
async def replenishment_suggestions(ctx: Annotated[TupleSessionContext, _view] = None):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.get_replenishment_suggestions(session)


# ── ANL-05: Margin Analytics ──────────────────────────────────────────────────

@router.get("/margins")
async def margin_analytics(ctx: Annotated[TupleSessionContext, _view] = None):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.get_margin_analytics(session)


# ── ANL-06: Dealer Scorecards ─────────────────────────────────────────────────

@router.get("/scorecards")
async def dealer_scorecards(ctx: Annotated[TupleSessionContext, _view] = None):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.get_dealer_scorecards(session)


@router.get("/scorecards/{partner_id}")
async def dealer_scorecard(
    partner_id: str,
    ctx: Annotated[TupleSessionContext, _view] = None,
):
    async with tenant_session(ctx.tenant_id) as session:
        return await services.get_dealer_scorecard(session, partner_id=partner_id)


# ── ANL-07: Natural-Language Query ────────────────────────────────────────────

@router.post("/query")
async def nl_query(
    body: dict,
    ctx: Annotated[TupleSessionContext, _view] = None,
):
    question = body.get("question", "").strip()
    if not question:
        raise HTTPException(status_code=422, detail="question is required")
    async with tenant_session(ctx.tenant_id) as session:
        return await services.natural_language_query(session, question=question)


# ── ANL-08: Report Builder ────────────────────────────────────────────────────

@router.get("/reports")
async def list_reports(ctx: Annotated[TupleSessionContext, _view] = None):
    return {
        "available_reports": [
            {"name": name, **meta}
            for name, meta in services.REPORT_DEFINITIONS.items()
        ]
    }


@router.post("/reports/run")
async def run_report(
    body: dict,
    ctx: Annotated[TupleSessionContext, _export] = None,
):
    report_name = body.get("report_name", "").strip()
    params = body.get("params", {})
    fmt = body.get("format", "json").lower()

    if not report_name:
        raise HTTPException(status_code=422, detail="report_name is required")
    if fmt not in ("json", "csv"):
        raise HTTPException(status_code=422, detail="format must be 'json' or 'csv'")

    async with tenant_session(ctx.tenant_id) as session:
        data, content_type = await services.run_report(session, report_name, params, fmt)

    if fmt == "csv":
        return Response(
            content=data,
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={report_name}.csv"},
        )
    return data
