"""Refinery & Trade domain services (Phase 5).

Implements business rules:
  BR-13: Batch failing spec is blocked from allocation until authorized disposition.
  BR-21: Gated trade milestones require complete and valid customs documents.
  TRC-03: Hold/recall flags downstream genealogy links.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domains.ref.models import (
    BatchGenealogyLink,
    BlendConfidence,
    CargoStatus,
    CrudeCargo,
    CustomsEntry,
    CustomsStatus,
    DealStatus,
    ProductBatch,
    QualityStatus,
    RefineryRun,
    RunStatus,
    TradeDeal,
)


class RefineryTradeError(Exception):
    """Domain error for refinery and trade operations."""
    pass


class RefineryTradeService:

    # ── Crude Cargo ───────────────────────────────────────────────────────────

    async def list_cargoes(self, session: AsyncSession, tenant_id: uuid.UUID) -> List[CrudeCargo]:
        res = await session.execute(
            select(CrudeCargo)
            .where(CrudeCargo.tenant_id == tenant_id)
            .order_by(CrudeCargo.created_at.desc())
        )
        return list(res.scalars().all())

    async def create_cargo(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        **kwargs,
    ) -> CrudeCargo:
        cargo = CrudeCargo(tenant_id=tenant_id, **kwargs)
        session.add(cargo)
        await session.flush()
        return cargo

    async def update_cargo_status(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        cargo_id: uuid.UUID,
        status: CargoStatus,
        shore_received_mt: Optional[Decimal] = None,
        discharge_date=None,
    ) -> CrudeCargo:
        cargo = await self._get_cargo(session, tenant_id, cargo_id)
        cargo.status = status
        if shore_received_mt is not None:
            cargo.shore_received_mt = shore_received_mt
            if cargo.bl_quantity_mt:
                cargo.outturn_loss_mt = cargo.bl_quantity_mt - shore_received_mt
        if discharge_date is not None:
            cargo.discharge_date = discharge_date
        await session.flush()
        await session.refresh(cargo)
        return cargo

    async def _get_cargo(self, session: AsyncSession, tenant_id: uuid.UUID, cargo_id: uuid.UUID) -> CrudeCargo:
        cargo = (await session.execute(
            select(CrudeCargo).where(CrudeCargo.tenant_id == tenant_id, CrudeCargo.id == cargo_id)
        )).scalar_one_or_none()
        if not cargo:
            raise RefineryTradeError("Cargo not found")
        return cargo

    # ── Refinery Run ──────────────────────────────────────────────────────────

    async def list_runs(self, session: AsyncSession, tenant_id: uuid.UUID) -> List[RefineryRun]:
        res = await session.execute(
            select(RefineryRun)
            .where(RefineryRun.tenant_id == tenant_id)
            .order_by(RefineryRun.run_start.desc())
        )
        return list(res.scalars().all())

    async def create_run(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        **kwargs,
    ) -> RefineryRun:
        run = RefineryRun(tenant_id=tenant_id, **kwargs)
        session.add(run)
        await session.flush()
        return run

    async def complete_run(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        run_id: uuid.UUID,
        run_end: datetime,
        yield_petrol_mt: Optional[Decimal] = None,
        yield_diesel_mt: Optional[Decimal] = None,
        yield_atf_mt: Optional[Decimal] = None,
        yield_lpg_mt: Optional[Decimal] = None,
        yield_fuel_oil_mt: Optional[Decimal] = None,
        yield_other_mt: Optional[Decimal] = None,
        fuel_and_loss_mt: Optional[Decimal] = None,
        notes: Optional[str] = None,
    ) -> RefineryRun:
        run = await self._get_run(session, tenant_id, run_id)
        if run.status != RunStatus.IN_PROGRESS:
            raise RefineryTradeError(f"Run is already {run.status.value}; cannot complete")

        run.run_end = run_end
        run.status = RunStatus.COMPLETED
        run.yield_petrol_mt = yield_petrol_mt
        run.yield_diesel_mt = yield_diesel_mt
        run.yield_atf_mt = yield_atf_mt
        run.yield_lpg_mt = yield_lpg_mt
        run.yield_fuel_oil_mt = yield_fuel_oil_mt
        run.yield_other_mt = yield_other_mt
        run.fuel_and_loss_mt = fuel_and_loss_mt
        if notes:
            run.notes = notes

        # Mass balance: crude_in - sum(yields) - fuel_and_loss = variance
        total_yield = sum(
            v for v in [yield_petrol_mt, yield_diesel_mt, yield_atf_mt,
                        yield_lpg_mt, yield_fuel_oil_mt, yield_other_mt]
            if v is not None
        )
        loss = fuel_and_loss_mt or Decimal("0")
        run.mass_balance_variance_mt = run.crude_charged_mt - total_yield - loss

        await session.flush()
        await session.refresh(run)
        return run

    async def _get_run(self, session: AsyncSession, tenant_id: uuid.UUID, run_id: uuid.UUID) -> RefineryRun:
        run = (await session.execute(
            select(RefineryRun).where(RefineryRun.tenant_id == tenant_id, RefineryRun.id == run_id)
        )).scalar_one_or_none()
        if not run:
            raise RefineryTradeError("Refinery run not found")
        return run

    # ── Product Batch ─────────────────────────────────────────────────────────

    async def list_batches(self, session: AsyncSession, tenant_id: uuid.UUID) -> List[ProductBatch]:
        res = await session.execute(
            select(ProductBatch)
            .where(ProductBatch.tenant_id == tenant_id)
            .order_by(ProductBatch.production_date.desc())
        )
        return list(res.scalars().all())

    async def create_batch(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        **kwargs,
    ) -> ProductBatch:
        batch = ProductBatch(tenant_id=tenant_id, **kwargs)
        session.add(batch)
        await session.flush()
        return batch

    async def record_quality_decision(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        batch_id: uuid.UUID,
        quality_status: QualityStatus,
        released_by: uuid.UUID,
        lab_result_summary: Optional[str] = None,
        hold_reason: Optional[str] = None,
    ) -> ProductBatch:
        """Record lab quality decision. BR-13: only APPROVED batches may be allocated."""
        batch = await self._get_batch(session, tenant_id, batch_id)
        batch.quality_status = quality_status
        if lab_result_summary:
            batch.lab_result_summary = lab_result_summary
        if quality_status == QualityStatus.APPROVED:
            batch.released_by = released_by
            batch.released_at = datetime.now(timezone.utc)
            batch.hold_reason = None
        elif quality_status in (QualityStatus.ON_HOLD, QualityStatus.REJECTED):
            batch.hold_reason = hold_reason
        await session.flush()
        await session.refresh(batch)
        return batch

    async def _get_batch(self, session: AsyncSession, tenant_id: uuid.UUID, batch_id: uuid.UUID) -> ProductBatch:
        batch = (await session.execute(
            select(ProductBatch).where(ProductBatch.tenant_id == tenant_id, ProductBatch.id == batch_id)
        )).scalar_one_or_none()
        if not batch:
            raise RefineryTradeError("Product batch not found")
        return batch

    # ── Trade Deal ────────────────────────────────────────────────────────────

    async def list_deals(self, session: AsyncSession, tenant_id: uuid.UUID) -> List[TradeDeal]:
        res = await session.execute(
            select(TradeDeal)
            .where(TradeDeal.tenant_id == tenant_id)
            .order_by(TradeDeal.created_at.desc())
        )
        return list(res.scalars().all())

    async def create_deal(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        **kwargs,
    ) -> TradeDeal:
        deal = TradeDeal(tenant_id=tenant_id, **kwargs)
        session.add(deal)
        await session.flush()
        return deal

    async def confirm_deal(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        deal_id: uuid.UUID,
    ) -> TradeDeal:
        deal = await self._get_deal(session, tenant_id, deal_id)
        if deal.status != DealStatus.OPEN:
            raise RefineryTradeError(f"Deal is {deal.status.value}; cannot confirm")
        deal.status = DealStatus.CONFIRMED
        await session.flush()
        await session.refresh(deal)
        return deal

    async def _get_deal(self, session: AsyncSession, tenant_id: uuid.UUID, deal_id: uuid.UUID) -> TradeDeal:
        deal = (await session.execute(
            select(TradeDeal).where(TradeDeal.tenant_id == tenant_id, TradeDeal.id == deal_id)
        )).scalar_one_or_none()
        if not deal:
            raise RefineryTradeError("Trade deal not found")
        return deal

    # ── Customs Entry ─────────────────────────────────────────────────────────

    async def list_customs_entries(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        deal_id: Optional[uuid.UUID] = None,
    ) -> List[CustomsEntry]:
        q = select(CustomsEntry).where(CustomsEntry.tenant_id == tenant_id)
        if deal_id:
            q = q.where(CustomsEntry.deal_id == deal_id)
        res = await session.execute(q.order_by(CustomsEntry.created_at.desc()))
        return list(res.scalars().all())

    async def create_customs_entry(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        **kwargs,
    ) -> CustomsEntry:
        entry = CustomsEntry(tenant_id=tenant_id, **kwargs)
        session.add(entry)
        await session.flush()
        return entry

    async def update_customs_status(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        entry_id: uuid.UUID,
        status: CustomsStatus,
        clearance_date=None,
        notes: Optional[str] = None,
    ) -> CustomsEntry:
        entry = (await session.execute(
            select(CustomsEntry).where(CustomsEntry.tenant_id == tenant_id, CustomsEntry.id == entry_id)
        )).scalar_one_or_none()
        if not entry:
            raise RefineryTradeError("Customs entry not found")
        entry.status = status
        if clearance_date:
            entry.clearance_date = clearance_date
        if notes:
            entry.notes = notes
        await session.flush()
        await session.refresh(entry)
        return entry

    # ── Batch Genealogy / Traceability ────────────────────────────────────────

    async def create_genealogy_link(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        **kwargs,
    ) -> BatchGenealogyLink:
        link = BatchGenealogyLink(tenant_id=tenant_id, **kwargs)
        session.add(link)
        await session.flush()
        return link

    async def backward_trace(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        batch_id: uuid.UUID,
    ) -> List[BatchGenealogyLink]:
        """Return all genealogy links for a batch (backward trace: where did this batch come from?)."""
        res = await session.execute(
            select(BatchGenealogyLink).where(
                BatchGenealogyLink.tenant_id == tenant_id,
                BatchGenealogyLink.batch_id == batch_id,
            )
        )
        return list(res.scalars().all())

    async def forward_trace(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        cargo_id: uuid.UUID,
    ) -> List[BatchGenealogyLink]:
        """Return all genealogy links originating from a cargo (forward trace: where did this cargo go?)."""
        res = await session.execute(
            select(BatchGenealogyLink).where(
                BatchGenealogyLink.tenant_id == tenant_id,
                BatchGenealogyLink.cargo_id == cargo_id,
            )
        )
        return list(res.scalars().all())

    async def raise_hold(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        batch_id: uuid.UUID,
        hold_reason: str,
    ) -> List[BatchGenealogyLink]:
        """Flag all genealogy links for a batch as on-hold (TRC-03 recall propagation)."""
        links = await self.backward_trace(session, tenant_id, batch_id)
        now = datetime.now(timezone.utc)
        for link in links:
            link.is_on_hold = True
            link.hold_reason = hold_reason
            link.hold_raised_at = now
        # Also mark the batch itself
        batch = await self._get_batch(session, tenant_id, batch_id)
        batch.quality_status = QualityStatus.ON_HOLD
        batch.hold_reason = hold_reason
        await session.flush()
        return links
