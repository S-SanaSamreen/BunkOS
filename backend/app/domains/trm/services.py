"""Terminal Management service layer (TRM-01 to TRM-09)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.trm.models import (
    GantryLoadingOrder, GantryStatus, LedgerEntryType,
    PermitStatus, PermitToWork, TerminalReceipt, TerminalStockLedger, TerminalTank,
    WeighbridgeRecord,
)
from app.domains.trm.schemas import (
    GantryAuthoriseRequest, GantryLoadRequest, GantryOrderCreate,
    LedgerAdjustmentCreate, PermitCreate, TerminalReceiptCreate, TerminalTankCreate,
    WeighbridgeCreate,
)


class TerminalError(Exception):
    pass


# ── Tank CRUD ─────────────────────────────────────────────────────────────────

async def list_tanks(session: AsyncSession, tenant_id: uuid.UUID) -> List[TerminalTank]:
    result = await session.execute(
        select(TerminalTank).where(TerminalTank.tenant_id == tenant_id).order_by(TerminalTank.tank_code)
    )
    return result.scalars().all()


async def create_tank(session: AsyncSession, tenant_id: uuid.UUID, body: TerminalTankCreate) -> TerminalTank:
    tank = TerminalTank(id=uuid.uuid4(), tenant_id=tenant_id, **body.model_dump())
    session.add(tank)
    await session.flush()
    return tank


# ── Receipts ──────────────────────────────────────────────────────────────────

async def list_receipts(session: AsyncSession, tenant_id: uuid.UUID) -> List[TerminalReceipt]:
    result = await session.execute(
        select(TerminalReceipt).where(TerminalReceipt.tenant_id == tenant_id).order_by(TerminalReceipt.received_at.desc())
    )
    return result.scalars().all()


async def create_receipt(
    session: AsyncSession, tenant_id: uuid.UUID, body: TerminalReceiptCreate
) -> TerminalReceipt:
    tank = await _get_tank(session, tenant_id, body.tank_id)
    receipt = TerminalReceipt(id=uuid.uuid4(), tenant_id=tenant_id, **body.model_dump())
    session.add(receipt)
    await session.flush()
    # Post ledger entry
    await _post_ledger(
        session, tenant_id, tank, LedgerEntryType.RECEIPT,
        body.quantity_kl, receipt.id, body.received_at, body.received_by,
    )
    return receipt


# ── Gantry Loading ────────────────────────────────────────────────────────────

async def list_loading_orders(session: AsyncSession, tenant_id: uuid.UUID) -> List[GantryLoadingOrder]:
    result = await session.execute(
        select(GantryLoadingOrder).where(GantryLoadingOrder.tenant_id == tenant_id).order_by(GantryLoadingOrder.created_at.desc())
    )
    return result.scalars().all()


async def create_loading_order(
    session: AsyncSession, tenant_id: uuid.UUID, body: GantryOrderCreate
) -> GantryLoadingOrder:
    await _get_tank(session, tenant_id, body.tank_id)
    order = GantryLoadingOrder(id=uuid.uuid4(), tenant_id=tenant_id, **body.model_dump())
    session.add(order)
    await session.flush()
    return order


async def authorise_loading(
    session: AsyncSession, tenant_id: uuid.UUID,
    order_id: uuid.UUID, user_id: uuid.UUID, body: GantryAuthoriseRequest,
) -> GantryLoadingOrder:
    order = await _get_order(session, tenant_id, order_id)
    if order.status != GantryStatus.PENDING:
        raise TerminalError("Order is not in PENDING status")
    if not body.pre_checks_passed:
        raise TerminalError("Pre-loading checks must pass before authorisation")
    order.pre_checks_passed = True
    order.status = GantryStatus.AUTHORISED
    order.authorised_by = user_id
    order.authorised_at = datetime.now(timezone.utc)
    await session.flush()
    return order


async def record_loading(
    session: AsyncSession, tenant_id: uuid.UUID,
    order_id: uuid.UUID, user_id: uuid.UUID, body: GantryLoadRequest,
) -> GantryLoadingOrder:
    order = await _get_order(session, tenant_id, order_id)
    if order.status != GantryStatus.AUTHORISED:
        raise TerminalError("Order must be AUTHORISED before recording load")
    tank = await _get_tank(session, tenant_id, order.tank_id)
    if tank.current_stock_kl < body.loaded_qty_kl:
        raise TerminalError("Insufficient stock in tank")
    order.loaded_qty_kl = body.loaded_qty_kl
    order.density_kg_l = body.density_kg_l
    order.temperature_c = body.temperature_c
    if body.seal_numbers:
        order.seal_numbers = body.seal_numbers
    order.status = GantryStatus.LOADED
    order.loaded_at = datetime.now(timezone.utc)
    await session.flush()
    # Post dispatch ledger entry (negative quantity)
    await _post_ledger(
        session, tenant_id, tank, LedgerEntryType.DISPATCH,
        -body.loaded_qty_kl, order.id, order.loaded_at, user_id,
    )
    return order


# ── Weighbridge ───────────────────────────────────────────────────────────────

async def create_weighbridge_record(
    session: AsyncSession, tenant_id: uuid.UUID, body: WeighbridgeCreate
) -> WeighbridgeRecord:
    net = body.gross_weight_kg - body.tare_weight_kg
    volume = None
    if body.density_kg_l and body.density_kg_l > 0:
        volume = (net / body.density_kg_l / Decimal("1000")).quantize(Decimal("0.0001"))
    record = WeighbridgeRecord(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        net_weight_kg=net,
        volume_kl=volume,
        **body.model_dump(),
    )
    session.add(record)
    await session.flush()
    return record


# ── Stock Ledger ──────────────────────────────────────────────────────────────

async def list_ledger(
    session: AsyncSession, tenant_id: uuid.UUID, tank_id: uuid.UUID
) -> List[TerminalStockLedger]:
    result = await session.execute(
        select(TerminalStockLedger)
        .where(TerminalStockLedger.tenant_id == tenant_id, TerminalStockLedger.tank_id == tank_id)
        .order_by(TerminalStockLedger.entry_at)
    )
    return result.scalars().all()


async def post_adjustment(
    session: AsyncSession, tenant_id: uuid.UUID,
    user_id: uuid.UUID, body: LedgerAdjustmentCreate,
) -> TerminalStockLedger:
    tank = await _get_tank(session, tenant_id, body.tank_id)
    return await _post_ledger(
        session, tenant_id, tank, LedgerEntryType.ADJUSTMENT,
        body.quantity_kl, None, body.entry_at, user_id, body.notes,
    )


# ── Permits to Work ───────────────────────────────────────────────────────────

async def list_permits(session: AsyncSession, tenant_id: uuid.UUID) -> List[PermitToWork]:
    result = await session.execute(
        select(PermitToWork).where(PermitToWork.tenant_id == tenant_id).order_by(PermitToWork.valid_from.desc())
    )
    return result.scalars().all()


async def create_permit(
    session: AsyncSession, tenant_id: uuid.UUID, user_id: uuid.UUID, body: PermitCreate
) -> PermitToWork:
    permit = PermitToWork(id=uuid.uuid4(), tenant_id=tenant_id, issued_by=user_id, **body.model_dump())
    session.add(permit)
    await session.flush()
    return permit


async def close_permit(
    session: AsyncSession, tenant_id: uuid.UUID, permit_id: uuid.UUID
) -> PermitToWork:
    permit = await _get_permit(session, tenant_id, permit_id)
    if permit.status not in (PermitStatus.OPEN, PermitStatus.ACTIVE):
        raise TerminalError("Permit is already closed or cancelled")
    permit.status = PermitStatus.CLOSED
    permit.closed_at = datetime.now(timezone.utc)
    await session.flush()
    return permit


# ── Internal helpers ──────────────────────────────────────────────────────────

async def _get_tank(session: AsyncSession, tenant_id: uuid.UUID, tank_id: uuid.UUID) -> TerminalTank:
    result = await session.execute(
        select(TerminalTank).where(TerminalTank.id == tank_id, TerminalTank.tenant_id == tenant_id)
    )
    tank = result.scalar_one_or_none()
    if not tank:
        raise TerminalError(f"Tank {tank_id} not found")
    return tank


async def _get_order(session: AsyncSession, tenant_id: uuid.UUID, order_id: uuid.UUID) -> GantryLoadingOrder:
    result = await session.execute(
        select(GantryLoadingOrder).where(
            GantryLoadingOrder.id == order_id, GantryLoadingOrder.tenant_id == tenant_id
        )
    )
    order = result.scalar_one_or_none()
    if not order:
        raise TerminalError(f"Loading order {order_id} not found")
    return order


async def _get_permit(session: AsyncSession, tenant_id: uuid.UUID, permit_id: uuid.UUID) -> PermitToWork:
    result = await session.execute(
        select(PermitToWork).where(PermitToWork.id == permit_id, PermitToWork.tenant_id == tenant_id)
    )
    permit = result.scalar_one_or_none()
    if not permit:
        raise TerminalError(f"Permit {permit_id} not found")
    return permit


async def _post_ledger(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    tank: TerminalTank,
    entry_type: LedgerEntryType,
    quantity_kl: Decimal,
    reference_id,
    entry_at: datetime,
    created_by: uuid.UUID,
    notes: str = None,
) -> TerminalStockLedger:
    new_balance = tank.current_stock_kl + quantity_kl
    tank.current_stock_kl = new_balance
    if entry_type == LedgerEntryType.DIP:
        tank.last_dip_kl = quantity_kl
        tank.last_dip_at = entry_at
    entry = TerminalStockLedger(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        tank_id=tank.id,
        entry_type=entry_type,
        reference_id=reference_id,
        quantity_kl=quantity_kl,
        balance_kl=new_balance,
        notes=notes,
        entry_at=entry_at,
        created_by=created_by,
    )
    session.add(entry)
    await session.flush()
    return entry
