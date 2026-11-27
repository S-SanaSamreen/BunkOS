"""Indent, allocation and supply chain order services (IND)."""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.ind.models import (
    AlertSeverity,
    AllocationQuota,
    DryOutAlert,
    IndentHeader,
    IndentItem,
    IndentStatus,
)
from app.domains.net.services import NetworkService
from app.domains.station.models import StorageTank


class IndentError(Exception):
    """Domain error in Indent operations."""
    pass


VALID_TRANSITIONS = {
    IndentStatus.INDENT: [IndentStatus.VALIDATION, IndentStatus.CANCELLED],
    IndentStatus.VALIDATION: [IndentStatus.CREDIT_CHECK, IndentStatus.CANCELLED],
    IndentStatus.CREDIT_CHECK: [IndentStatus.ALLOCATION, IndentStatus.CANCELLED],
    IndentStatus.ALLOCATION: [IndentStatus.APPROVAL, IndentStatus.CANCELLED],
    IndentStatus.APPROVAL: [IndentStatus.DISPATCH_ORDER, IndentStatus.CANCELLED],
    IndentStatus.DISPATCH_ORDER: [IndentStatus.LOADING, IndentStatus.CANCELLED],
    IndentStatus.LOADING: [IndentStatus.IN_TRANSIT, IndentStatus.CANCELLED],
    IndentStatus.IN_TRANSIT: [IndentStatus.RECEIVED, IndentStatus.CANCELLED],
    IndentStatus.RECEIVED: [IndentStatus.INVOICED],
    IndentStatus.INVOICED: [IndentStatus.CLOSED],
    IndentStatus.CLOSED: [],
    IndentStatus.CANCELLED: [],
}


class IndentService:
    def __init__(self):
        self.net_svc = NetworkService()

    async def create_indent(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        source_node_id: uuid.UUID,
        destination_node_id: uuid.UUID,
        requested_delivery_date: date,
        items_data: List[Dict[str, Any]],
        partner_id: Optional[uuid.UUID] = None,
        created_by: Optional[uuid.UUID] = None,
    ) -> IndentHeader:
        """Create a new supply indent requisition."""
        indent_num = f"IND-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

        indent = IndentHeader(
            tenant_id=tenant_id,
            indent_number=indent_num,
            source_node_id=source_node_id,
            destination_node_id=destination_node_id,
            partner_id=partner_id,
            requested_delivery_date=requested_delivery_date,
            status=IndentStatus.INDENT,
            created_by=created_by,
        )
        session.add(indent)
        await session.flush()

        total_volume = Decimal("0.0000")
        total_amount = Decimal("0.0000")

        for item in items_data:
            qty = Decimal(str(item["requested_quantity_litres"]))
            unit_price = Decimal(str(item.get("unit_price", 0)))
            tax_amt = Decimal(str(item.get("tax_amount", 0)))
            item_total = (qty * unit_price) + tax_amt

            indent_item = IndentItem(
                tenant_id=tenant_id,
                indent_id=indent.id,
                product_id=item["product_id"],
                requested_quantity_litres=qty,
                allocated_quantity_litres=qty,
                unit_price=unit_price,
                tax_amount=tax_amt,
                total_amount=item_total,
            )
            session.add(indent_item)
            total_volume += qty
            total_amount += item_total

        indent.total_volume_litres = total_volume
        indent.estimated_amount = total_amount
        await session.flush()
        return await self.get_indent(session, tenant_id, indent.id)

    async def get_indent(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        indent_id: uuid.UUID,
    ) -> Optional[IndentHeader]:
        """Fetch indent with its items."""
        query = (
            select(IndentHeader)
            .options(selectinload(IndentHeader.items))
            .where(IndentHeader.tenant_id == tenant_id, IndentHeader.id == indent_id)
        )
        res = await session.execute(query)
        return res.scalar_one_or_none()

    async def list_indents(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        status_filter: Optional[IndentStatus] = None,
    ) -> List[IndentHeader]:
        """List all indents with their line items."""
        query = (
            select(IndentHeader)
            .options(selectinload(IndentHeader.items))
            .where(IndentHeader.tenant_id == tenant_id)
        )
        if status_filter:
            query = query.where(IndentHeader.status == status_filter)
        res = await session.execute(query.order_by(IndentHeader.created_at.desc()))
        return list(res.scalars().all())

    async def transition_indent(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        indent_id: uuid.UUID,
        target_status: IndentStatus,
        cancellation_reason: Optional[str] = None,
    ) -> IndentHeader:
        """Perform verified lifecycle state transition on an indent."""
        indent = await self.get_indent(session, tenant_id, indent_id)
        if not indent:
            raise IndentError(f"Indent {indent_id} not found")

        current = indent.status
        allowed = VALID_TRANSITIONS.get(current, [])
        if target_status not in allowed:
            raise IndentError(f"Invalid transition from {current} to {target_status}. Allowed: {allowed}")

        if target_status == IndentStatus.CANCELLED:
            if not cancellation_reason:
                raise IndentError("Cancellation reason is mandatory when cancelling an order")
            indent.cancellation_reason = cancellation_reason

        indent.status = target_status
        await session.flush()
        await session.refresh(indent)
        return await self.get_indent(session, tenant_id, indent.id)

    async def check_credit(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        indent_id: uuid.UUID,
    ) -> bool:
        """Validate indent amount against trading partner's available credit."""
        indent = await self.get_indent(session, tenant_id, indent_id)
        if not indent:
            raise IndentError("Indent not found")
        if not indent.partner_id:
            return True  # Internal station transfer, no commercial partner credit check required

        effective_limit = await self.net_svc.get_effective_credit_limit(session, tenant_id, indent.partner_id)
        if indent.estimated_amount > effective_limit:
            raise IndentError(
                f"Indent value ₹{indent.estimated_amount} exceeds available partner credit limit ₹{effective_limit}"
            )
        return True

    async def allocate_quota(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        node_id: uuid.UUID,
        product_id: uuid.UUID,
        quantity_litres: Decimal,
        period_month: int,
        period_year: int,
    ) -> AllocationQuota:
        """Record or update quota utilization for shortage prioritization."""
        query = select(AllocationQuota).where(
            AllocationQuota.tenant_id == tenant_id,
            AllocationQuota.node_id == node_id,
            AllocationQuota.product_id == product_id,
            AllocationQuota.period_month == period_month,
            AllocationQuota.period_year == period_year,
        )
        res = await session.execute(query)
        quota = res.scalar_one_or_none()

        if quota:
            quota.utilized_quota_litres += quantity_litres
        else:
            quota = AllocationQuota(
                tenant_id=tenant_id,
                node_id=node_id,
                product_id=product_id,
                period_month=period_month,
                period_year=period_year,
                allocated_quota_litres=quantity_litres * Decimal("2.0"),
                utilized_quota_litres=quantity_litres,
            )
            session.add(quota)

        await session.flush()
        return quota

    async def check_dry_out(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        node_id: uuid.UUID,
        tank_id: uuid.UUID,
        product_id: uuid.UUID,
        current_stock_litres: Decimal,
        daily_run_rate_litres: Decimal,
    ) -> Optional[DryOutAlert]:
        """Project hours to dry out and raise alarm if critically low."""
        if daily_run_rate_litres <= 0:
            return None

        hours_to_dry_out = (current_stock_litres / (daily_run_rate_litres / Decimal("24.0"))).quantize(Decimal("0.01"))

        severity = AlertSeverity.LOW
        if hours_to_dry_out <= Decimal("12.0"):
            severity = AlertSeverity.CRITICAL
        elif hours_to_dry_out <= Decimal("24.0"):
            severity = AlertSeverity.HIGH
        elif hours_to_dry_out <= Decimal("48.0"):
            severity = AlertSeverity.MEDIUM

        alert = DryOutAlert(
            tenant_id=tenant_id,
            node_id=node_id,
            tank_id=tank_id,
            product_id=product_id,
            current_stock_litres=current_stock_litres,
            daily_run_rate_litres=daily_run_rate_litres,
            projected_hours_to_dry_out=hours_to_dry_out,
            severity=severity,
            is_resolved=False,
        )
        session.add(alert)
        await session.flush()
        return alert
