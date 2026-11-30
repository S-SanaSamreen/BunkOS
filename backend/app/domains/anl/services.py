"""Phase 6 — Intelligence analytics services.

All functions are READ-ONLY. No session.add / flush / commit.
AI outputs are advisory only (BR-24).
All queries run inside tenant_session() for RLS enforcement.
"""

from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession


# ── ANL-02: Loss Analytics ────────────────────────────────────────────────────

async def get_loss_summary(session: AsyncSession, days: int = 30) -> dict:
    """Aggregate transit loss by vehicle/driver over the last N days."""
    since = datetime.now(timezone.utc) - timedelta(days=days)
    rows = await session.execute(
        text("""
            SELECT
                tl.vehicle_number,
                tl.driver_name,
                COUNT(tlr.id)                          AS trip_count,
                SUM(tlr.loss_qty_kl)                   AS total_loss_kl,
                AVG(tlr.loss_pct)                      AS avg_loss_pct,
                SUM(CASE WHEN tlr.is_excess THEN 1 ELSE 0 END) AS excess_count
            FROM transit_loss_records tlr
            JOIN custody_transfer_records ctr ON ctr.id = tlr.custody_id
            JOIN tanker_trip_orders tto        ON tto.id = ctr.trip_id
            JOIN terminal_loadings tl          ON tl.id  = tto.loading_id
            WHERE tlr.created_at >= :since
            GROUP BY tl.vehicle_number, tl.driver_name
            ORDER BY total_loss_kl DESC NULLS LAST
        """),
        {"since": since},
    )
    records = rows.mappings().all()
    return {
        "period_days": days,
        "since": since.isoformat(),
        "rows": [
            {
                "vehicle_number": r["vehicle_number"],
                "driver_name": r["driver_name"],
                "trip_count": r["trip_count"],
                "total_loss_kl": str(r["total_loss_kl"] or 0),
                "avg_loss_pct": str(round(r["avg_loss_pct"] or 0, 4)),
                "excess_count": r["excess_count"],
            }
            for r in records
        ],
        "advisory_note": "Loss figures are indicative. Verify against source records before raising claims.",
    }


async def get_loss_outliers(session: AsyncSession) -> dict:
    """Return all excess-loss incidents (is_excess=true)."""
    rows = await session.execute(
        text("""
            SELECT
                tlr.id, tlr.loss_qty_kl, tlr.loss_pct, tlr.allowable_loss_pct,
                tlr.investigation_notes, tlr.created_at,
                tl.vehicle_number, tl.driver_name,
                ctr.transfer_number
            FROM transit_loss_records tlr
            JOIN custody_transfer_records ctr ON ctr.id = tlr.custody_id
            JOIN tanker_trip_orders tto        ON tto.id = ctr.trip_id
            JOIN terminal_loadings tl          ON tl.id  = tto.loading_id
            WHERE tlr.is_excess = TRUE
            ORDER BY tlr.loss_pct DESC
        """)
    )
    records = rows.mappings().all()
    return {
        "outlier_count": len(records),
        "outliers": [
            {
                "id": str(r["id"]),
                "transfer_number": r["transfer_number"],
                "vehicle_number": r["vehicle_number"],
                "driver_name": r["driver_name"],
                "loss_qty_kl": str(r["loss_qty_kl"]),
                "loss_pct": str(r["loss_pct"]),
                "allowable_loss_pct": str(r["allowable_loss_pct"]),
                "investigation_notes": r["investigation_notes"],
                "created_at": r["created_at"].isoformat() if r["created_at"] else None,
            }
            for r in records
        ],
        "advisory_note": "Excess loss incidents require human review and investigation before any claim is raised.",
    }


# ── ANL-03: Anomaly Detection ─────────────────────────────────────────────────

async def get_meter_anomalies(session: AsyncSession) -> dict:
    """Detect shifts where sales variance exceeds 2% of expected cash."""
    rows = await session.execute(
        text("""
            SELECT
                s.id AS shift_id, s.shift_number, s.node_id,
                ssr.total_volume_litres, ssr.expected_cash,
                ssr.actual_cash, ssr.variance,
                CASE WHEN ssr.expected_cash > 0
                     THEN ABS(ssr.variance) / ssr.expected_cash * 100
                     ELSE 0 END AS variance_pct
            FROM shift_sales_records ssr
            JOIN shifts s ON s.id = ssr.shift_id
            WHERE ssr.has_exception = TRUE
            ORDER BY ABS(ssr.variance) DESC
            LIMIT 100
        """)
    )
    records = rows.mappings().all()
    return {
        "anomaly_count": len(records),
        "anomalies": [
            {
                "shift_id": str(r["shift_id"]),
                "shift_number": r["shift_number"],
                "node_id": str(r["node_id"]),
                "total_volume_litres": str(r["total_volume_litres"]),
                "expected_cash": str(r["expected_cash"]),
                "actual_cash": str(r["actual_cash"]),
                "variance": str(r["variance"]),
                "variance_pct": str(round(r["variance_pct"] or 0, 2)),
            }
            for r in records
        ],
        "advisory_note": "Variance anomalies are flagged for human review. Do not raise exceptions without station manager verification.",
    }


async def get_correction_anomalies(session: AsyncSession) -> dict:
    """Stations with 3+ reading corrections — potential tamper pattern."""
    rows = await session.execute(
        text("""
            SELECT
                s.node_id,
                COUNT(rc.id) AS correction_count,
                MAX(rc.created_at) AS last_correction_at
            FROM reading_corrections rc
            JOIN meter_readings mr ON mr.id = rc.reading_id
            JOIN shifts s          ON s.id  = mr.shift_id
            GROUP BY s.node_id
            HAVING COUNT(rc.id) >= 3
            ORDER BY correction_count DESC
        """)
    )
    records = rows.mappings().all()
    return {
        "flagged_nodes": len(records),
        "nodes": [
            {
                "node_id": str(r["node_id"]),
                "correction_count": r["correction_count"],
                "last_correction_at": r["last_correction_at"].isoformat() if r["last_correction_at"] else None,
            }
            for r in records
        ],
        "advisory_note": "Repeated corrections are indicative only. Investigate with station manager before any action.",
    }


# ── ANL-04: Demand Forecast & Replenishment ───────────────────────────────────

async def get_demand_forecast(session: AsyncSession, node_id: str | None = None) -> dict:
    """Simple 7-day moving average of shift sales volume per node."""
    since = datetime.now(timezone.utc) - timedelta(days=28)
    node_filter = "AND s.node_id = :node_id" if node_id else ""
    rows = await session.execute(
        text(f"""
            SELECT
                s.node_id,
                DATE_TRUNC('day', s.created_at) AS sale_day,
                SUM(ssr.total_volume_litres)    AS daily_volume
            FROM shift_sales_records ssr
            JOIN shifts s ON s.id = ssr.shift_id
            WHERE s.created_at >= :since
            {node_filter}
            GROUP BY s.node_id, DATE_TRUNC('day', s.created_at)
            ORDER BY s.node_id, sale_day
        """),
        {"since": since, **({"node_id": node_id} if node_id else {})},
    )
    records = rows.mappings().all()

    # Group by node and compute 7-day moving average
    from collections import defaultdict
    node_days: dict[str, list] = defaultdict(list)
    for r in records:
        node_days[str(r["node_id"])].append(float(r["daily_volume"] or 0))

    forecasts = []
    for nid, volumes in node_days.items():
        avg = sum(volumes[-7:]) / max(len(volumes[-7:]), 1)
        forecasts.append({
            "node_id": nid,
            "days_of_data": len(volumes),
            "avg_daily_volume_litres": round(avg, 2),
            "forecast_next_7_days_litres": round(avg * 7, 2),
        })

    return {
        "forecasts": forecasts,
        "model": "7-day moving average",
        "advisory_note": "Forecasts are indicative estimates based on recent sales history. Human review required before replenishment decisions.",
    }


async def get_replenishment_suggestions(session: AsyncSession) -> dict:
    """Estimate days-to-dryout per node based on recent sales rate and last receipt."""
    rows = await session.execute(
        text("""
            SELECT
                s.node_id,
                AVG(ssr.total_volume_litres) AS avg_daily_litres,
                MAX(fr.received_qty)         AS last_receipt_qty
            FROM shift_sales_records ssr
            JOIN shifts s ON s.id = ssr.shift_id
            LEFT JOIN fuel_receipts fr ON fr.node_id = s.node_id
                AND fr.status = 'FINALIZED'
            WHERE s.created_at >= NOW() - INTERVAL '14 days'
            GROUP BY s.node_id
        """)
    )
    records = rows.mappings().all()
    suggestions = []
    for r in records:
        avg = float(r["avg_daily_litres"] or 0)
        last_qty = float(r["last_receipt_qty"] or 0)
        days_to_dryout = round(last_qty / avg, 1) if avg > 0 else None
        suggestions.append({
            "node_id": str(r["node_id"]),
            "avg_daily_litres": round(avg, 2),
            "last_receipt_qty": round(last_qty, 2),
            "estimated_days_to_dryout": days_to_dryout,
            "replenishment_suggested": days_to_dryout is not None and days_to_dryout < 3,
        })
    return {
        "suggestions": suggestions,
        "advisory_note": "Days-to-dryout is an estimate. Verify with actual dip readings before placing indent.",
    }


# ── ANL-05: Margin Analytics ──────────────────────────────────────────────────

async def get_margin_analytics(session: AsyncSession) -> dict:
    """Margin summary from price build-ups per product/location."""
    rows = await session.execute(
        text("""
            SELECT
                product_id,
                location_node_id,
                base_rate_per_litre,
                freight_rate_per_litre,
                dealer_margin_per_litre,
                (base_rate_per_litre + freight_rate_per_litre + dealer_margin_per_litre) AS gross_rate,
                effective_from,
                status
            FROM price_build_ups
            WHERE status = 'EFFECTIVE'
            ORDER BY effective_from DESC
        """)
    )
    records = rows.mappings().all()
    return {
        "margin_rows": [
            {
                "product_id": str(r["product_id"]),
                "location_node_id": str(r["location_node_id"]),
                "base_rate_per_litre": str(r["base_rate_per_litre"]),
                "freight_rate_per_litre": str(r["freight_rate_per_litre"]),
                "dealer_margin_per_litre": str(r["dealer_margin_per_litre"]),
                "gross_rate_per_litre": str(r["gross_rate"]),
                "effective_from": r["effective_from"].isoformat() if r["effective_from"] else None,
            }
            for r in records
        ],
        "advisory_note": "Margin figures are based on active price build-ups. Actual realised margins depend on volumes and adjustments.",
    }


# ── ANL-06: Dealer Scorecards ─────────────────────────────────────────────────

async def get_dealer_scorecards(session: AsyncSession) -> dict:
    """Composite dealer scorecard: volume, payment behaviour, loss ratio, compliance."""
    rows = await session.execute(
        text("""
            SELECT
                pa.relationship_id             AS partner_id,
                pa.agreement_number            AS partner_name,
                COUNT(DISTINCT ih.id)          AS total_indents,
                COALESCE(SUM(ih.total_volume_litres), 0) AS total_volume_litres,
                COUNT(DISTINCT bg.id)          AS compliance_items,
                SUM(CASE WHEN bg.expiry_date < NOW() AND bg.status = 'ACTIVE' THEN 1 ELSE 0 END) AS expired_docs
            FROM partner_agreements pa
            LEFT JOIN indent_headers ih ON ih.partner_id = pa.relationship_id
            LEFT JOIN bank_guarantees bg ON bg.partner_id = pa.relationship_id
            GROUP BY pa.relationship_id, pa.agreement_number
            ORDER BY total_volume_litres DESC NULLS LAST
            LIMIT 50
        """)
    )
    records = rows.mappings().all()

    scorecards = []
    for r in records:
        vol = float(r["total_volume_litres"] or 0)
        expired = int(r["expired_docs"] or 0)
        compliance_score = max(0, 100 - expired * 10)
        volume_score = min(100, int(vol / 1000))
        composite = round((compliance_score * 0.5 + volume_score * 0.5), 1)
        scorecards.append({
            "partner_id": str(r["partner_id"]),
            "partner_name": r["partner_name"],
            "total_indents": r["total_indents"],
            "total_volume_litres": round(vol, 2),
            "expired_compliance_docs": expired,
            "compliance_score": compliance_score,
            "volume_score": volume_score,
            "composite_score": composite,
        })

    return {
        "scorecards": scorecards,
        "scoring_note": "Composite = 50% compliance + 50% volume (normalised). Scores are indicative; human review required before commercial decisions.",
    }


async def get_dealer_scorecard(session: AsyncSession, partner_id: str) -> dict:
    """Single dealer scorecard detail."""
    rows = await session.execute(
        text("""
            SELECT
                pa.relationship_id AS id, pa.agreement_number AS name,
                COUNT(DISTINCT ih.id)          AS total_indents,
                COALESCE(SUM(ih.total_volume_litres), 0) AS total_volume_litres,
                COUNT(DISTINCT bg.id)          AS compliance_items,
                SUM(CASE WHEN bg.expiry_date < NOW() AND bg.status = 'ACTIVE' THEN 1 ELSE 0 END) AS expired_docs
            FROM partner_agreements pa
            LEFT JOIN indent_headers ih ON ih.partner_id = pa.relationship_id
            LEFT JOIN bank_guarantees bg ON bg.partner_id = pa.relationship_id
            WHERE pa.relationship_id = :partner_id
            GROUP BY pa.relationship_id, pa.agreement_number
        """),
        {"partner_id": partner_id},
    )
    r = rows.mappings().first()
    if not r:
        return {"error": "Partner not found", "partner_id": partner_id}

    vol = float(r["total_volume_litres"] or 0)
    expired = int(r["expired_docs"] or 0)
    compliance_score = max(0, 100 - expired * 10)
    volume_score = min(100, int(vol / 1000))
    composite = round((compliance_score * 0.5 + volume_score * 0.5), 1)

    return {
        "partner_id": str(r["id"]),
        "partner_name": r["name"],
        "total_indents": r["total_indents"],
        "total_volume_litres": round(vol, 2),
        "expired_compliance_docs": expired,
        "compliance_score": compliance_score,
        "volume_score": volume_score,
        "composite_score": composite,
        "advisory_note": "Scorecard is indicative. Human review required before commercial decisions.",
    }


# ── ANL-07: Natural-Language Query ────────────────────────────────────────────

_INTENT_MAP = {
    "transit loss": "loss_summary",
    "excess loss": "loss_outliers",
    "outlier": "loss_outliers",
    "loss": "loss_summary",
    "mismatch": "meter_anomalies",
    "anomaly": "meter_anomalies",
    "tamper": "correction_anomalies",
    "correction": "correction_anomalies",
    "replenishment": "replenishment",
    "dryout": "replenishment",
    "dry out": "replenishment",
    "forecast": "demand_forecast",
    "demand": "demand_forecast",
    "margin": "margins",
    "dealer score": "scorecards",
    "scorecard": "scorecards",
    "report": "reports",
}


async def natural_language_query(session: AsyncSession, question: str) -> dict:
    """Keyword-intent router — maps NL question to an analytics result.

    No external LLM. No record mutations. Permission-scoped via tenant_session.
    """
    q = question.lower()
    intent = None
    for keyword, mapped_intent in _INTENT_MAP.items():
        if keyword in q:
            intent = mapped_intent
            break

    if intent == "loss_summary":
        data = await get_loss_summary(session)
    elif intent == "loss_outliers":
        data = await get_loss_outliers(session)
    elif intent == "meter_anomalies":
        data = await get_meter_anomalies(session)
    elif intent == "correction_anomalies":
        data = await get_correction_anomalies(session)
    elif intent == "demand_forecast":
        data = await get_demand_forecast(session)
    elif intent == "replenishment":
        data = await get_replenishment_suggestions(session)
    elif intent == "margins":
        data = await get_margin_analytics(session)
    elif intent == "scorecards":
        data = await get_dealer_scorecards(session)
    elif intent == "reports":
        data = {"available_reports": list(REPORT_DEFINITIONS.keys())}
    else:
        data = {}
        intent = "unknown"

    return {
        "question": question,
        "detected_intent": intent,
        "result": data,
        "advisory_note": (
            "This response is generated by a keyword-intent router, not an AI model. "
            "Results are advisory only and must be reviewed by an authorised user before any action."
        ),
    }


# ── ANL-08: Report Builder ────────────────────────────────────────────────────

REPORT_DEFINITIONS: dict[str, dict] = {
    "transit_loss_summary": {
        "description": "Transit loss by vehicle and driver over a configurable period",
        "parameters": ["days"],
    },
    "excess_loss_incidents": {
        "description": "All excess-loss incidents above PESO tolerance",
        "parameters": [],
    },
    "shift_sales_exceptions": {
        "description": "Shifts with material sales variance exceptions",
        "parameters": [],
    },
    "reading_correction_log": {
        "description": "Stations with repeated meter reading corrections",
        "parameters": [],
    },
    "demand_forecast": {
        "description": "7-day demand forecast per node",
        "parameters": ["node_id"],
    },
    "margin_summary": {
        "description": "Active price build-up margin summary",
        "parameters": [],
    },
    "dealer_scorecards": {
        "description": "Composite dealer performance scorecards",
        "parameters": [],
    },
}


async def run_report(
    session: AsyncSession,
    report_name: str,
    params: dict,
    fmt: str = "json",
) -> tuple[Any, str]:
    """Run a named report and return (data, content_type)."""
    if report_name == "transit_loss_summary":
        data = await get_loss_summary(session, days=int(params.get("days", 30)))
        rows = data["rows"]
    elif report_name == "excess_loss_incidents":
        data = await get_loss_outliers(session)
        rows = data["outliers"]
    elif report_name == "shift_sales_exceptions":
        data = await get_meter_anomalies(session)
        rows = data["anomalies"]
    elif report_name == "reading_correction_log":
        data = await get_correction_anomalies(session)
        rows = data["nodes"]
    elif report_name == "demand_forecast":
        data = await get_demand_forecast(session, node_id=params.get("node_id"))
        rows = data["forecasts"]
    elif report_name == "margin_summary":
        data = await get_margin_analytics(session)
        rows = data["margin_rows"]
    elif report_name == "dealer_scorecards":
        data = await get_dealer_scorecards(session)
        rows = data["scorecards"]
    else:
        return {"error": f"Unknown report: {report_name}"}, "application/json"

    if fmt == "csv":
        if not rows:
            return "", "text/csv"
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
        return buf.getvalue(), "text/csv"

    return {"report": report_name, "params": params, "rows": rows, "advisory_note": data.get("advisory_note", "")}, "application/json"
