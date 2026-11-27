"""Pricing and Tax calculation services (PRC)."""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.prc.models import (
    MarginSchedule,
    PriceBuildUp,
    PriceRevisionStatus,
    PricingScheme,
    TaxRateType,
    TaxRule,
    TaxType,
)


class PricingError(Exception):
    """Domain error in Pricing operations."""
    pass


class PricingService:
    async def create_price_build_up(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        product_id: uuid.UUID,
        location_node_id: uuid.UUID,
        base_rate: Decimal,
        freight_rate: Decimal = Decimal("0.0000"),
        dealer_margin: Decimal = Decimal("0.0000"),
        effective_from: Optional[datetime] = None,
        approved_by: Optional[uuid.UUID] = None,
    ) -> PriceBuildUp:
        """Create a scheduled price build-up."""
        eff_from = effective_from or datetime.now(timezone.utc)
        build_up = PriceBuildUp(
            tenant_id=tenant_id,
            product_id=product_id,
            location_node_id=location_node_id,
            base_rate_per_litre=base_rate,
            freight_rate_per_litre=freight_rate,
            dealer_margin_per_litre=dealer_margin,
            effective_from=eff_from,
            status=PriceRevisionStatus.EFFECTIVE,
            approved_by=approved_by,
        )
        session.add(build_up)
        await session.flush()
        return build_up

    async def get_effective_price_build_up(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        product_id: uuid.UUID,
        location_node_id: uuid.UUID,
        at_time: Optional[datetime] = None,
    ) -> Optional[PriceBuildUp]:
        """Fetch the effective price build-up for a product and location at a given timestamp."""
        check_time = at_time or datetime.now(timezone.utc)
        query = (
            select(PriceBuildUp)
            .where(
                PriceBuildUp.tenant_id == tenant_id,
                PriceBuildUp.product_id == product_id,
                PriceBuildUp.location_node_id == location_node_id,
                PriceBuildUp.status == PriceRevisionStatus.EFFECTIVE,
                PriceBuildUp.effective_from <= check_time,
                (PriceBuildUp.effective_to.is_(None) | (PriceBuildUp.effective_to >= check_time)),
            )
            .order_by(PriceBuildUp.effective_from.desc())
        )
        res = await session.execute(query)
        return res.scalars().first()

    async def create_tax_rule(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        jurisdiction_code: str,
        product_id: uuid.UUID,
        tax_type: TaxType,
        rate_type: TaxRateType,
        rate_value: Decimal,
        effective_from: Optional[datetime] = None,
        effective_to: Optional[datetime] = None,
    ) -> TaxRule:
        """Configure statutory versioned tax rule."""
        eff_from = effective_from or datetime.now(timezone.utc)
        rule = TaxRule(
            tenant_id=tenant_id,
            jurisdiction_code=jurisdiction_code,
            product_id=product_id,
            tax_type=tax_type,
            rate_type=rate_type,
            rate_value=rate_value,
            effective_from=eff_from,
            effective_to=effective_to,
            is_active=True,
        )
        session.add(rule)
        await session.flush()
        return rule

    async def resolve_taxes(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        product_id: uuid.UUID,
        jurisdiction_code: str,
        base_amount: Decimal,
        quantity_litres: Decimal,
        at_time: Optional[datetime] = None,
    ) -> Dict[str, Decimal]:
        """Calculate applicable statutory taxes per jurisdiction and product."""
        check_time = at_time or datetime.now(timezone.utc)
        query = select(TaxRule).where(
            TaxRule.tenant_id == tenant_id,
            TaxRule.product_id == product_id,
            TaxRule.jurisdiction_code == jurisdiction_code,
            TaxRule.is_active.is_(True),
            TaxRule.effective_from <= check_time,
            (TaxRule.effective_to.is_(None) | (TaxRule.effective_to >= check_time)),
        )
        rules = (await session.execute(query)).scalars().all()

        tax_breakdown: Dict[str, Decimal] = {}
        total_tax = Decimal("0.0000")

        for r in rules:
            if r.rate_type == TaxRateType.PERCENTAGE:
                amount = (base_amount * r.rate_value) / Decimal("100.0")
            else:
                amount = quantity_litres * r.rate_value
            amount = amount.quantize(Decimal("0.0001"))
            tax_breakdown[f"{r.tax_type.value}_{r.jurisdiction_code}"] = amount
            total_tax += amount

        tax_breakdown["TOTAL_TAX"] = total_tax
        return tax_breakdown

    async def calculate_order_pricing(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        product_id: uuid.UUID,
        location_node_id: uuid.UUID,
        jurisdiction_code: str,
        quantity_litres: Decimal,
        at_time: Optional[datetime] = None,
    ) -> Dict[str, Decimal]:
        """Perform end-to-end pricing calculation: base, freight, margin, tax, and gross total."""
        build_up = await self.get_effective_price_build_up(session, tenant_id, product_id, location_node_id, at_time)
        if not build_up:
            raise PricingError(f"No effective price build-up found for product {product_id} at node {location_node_id}")

        unit_base = build_up.base_rate_per_litre + build_up.freight_rate_per_litre + build_up.dealer_margin_per_litre
        base_total = (unit_base * quantity_litres).quantize(Decimal("0.0001"))

        taxes = await self.resolve_taxes(session, tenant_id, product_id, jurisdiction_code, base_total, quantity_litres, at_time)
        total_tax = taxes.get("TOTAL_TAX", Decimal("0.0000"))
        gross_total = base_total + total_tax
        unit_gross = (gross_total / quantity_litres).quantize(Decimal("0.0001")) if quantity_litres > 0 else unit_base

        return {
            "unit_base_rate": unit_base,
            "unit_gross_price": unit_gross,
            "base_total": base_total,
            "tax_total": total_tax,
            "gross_total": gross_total,
            "taxes": taxes,
        }

    async def create_margin_schedule(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        product_id: uuid.UUID,
        slab_min_kl: Decimal,
        slab_max_kl: Optional[Decimal],
        margin_rate_per_litre: Decimal,
        effective_from: date,
        effective_to: Optional[date] = None,
    ) -> MarginSchedule:
        """Create volume-slab dealer margin schedule."""
        sched = MarginSchedule(
            tenant_id=tenant_id,
            product_id=product_id,
            slab_min_kl=slab_min_kl,
            slab_max_kl=slab_max_kl,
            margin_rate_per_litre=margin_rate_per_litre,
            effective_from=effective_from,
            effective_to=effective_to,
        )
        session.add(sched)
        await session.flush()
        return sched

    async def resolve_margin_rate(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        product_id: uuid.UUID,
        volume_kl: Decimal,
        at_date: Optional[date] = None,
    ) -> Decimal:
        """Resolve applicable dealer margin rate for a specific volume."""
        check_date = at_date or date.today()
        query = select(MarginSchedule).where(
            MarginSchedule.tenant_id == tenant_id,
            MarginSchedule.product_id == product_id,
            MarginSchedule.slab_min_kl <= volume_kl,
            (MarginSchedule.slab_max_kl.is_(None) | (MarginSchedule.slab_max_kl >= volume_kl)),
            MarginSchedule.effective_from <= check_date,
            (MarginSchedule.effective_to.is_(None) | (MarginSchedule.effective_to >= check_date)),
        )
        res = await session.execute(query)
        sched = res.scalars().first()
        return sched.margin_rate_per_litre if sched else Decimal("0.0000")
