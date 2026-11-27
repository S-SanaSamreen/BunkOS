"""Logistics domain services for Phase 4 (Terminals & Logistics)."""

from typing import List, Optional
from uuid import UUID
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert, update, delete

from app.domains.logistics.models import Terminal, Vehicle, Trip, Seal, DeliveryProof, TransitLoss
from app.core.exceptions import NotFoundError


class LogisticsError(Exception):
    pass


class LogisticsService:
    """Business‑logic layer for terminals, vehicles, trips and related entities.
    All methods enforce tenant isolation via the provided AsyncSession (which already has
    the tenant_id set by the router's `tenant_session` context manager).
    """

    # ---------- Terminal ----------
    async def create_terminal(self, session: AsyncSession, tenant_id: UUID, name: str, location: Optional[str], capacity_litres: float) -> Terminal:
        stmt = insert(Terminal).values(
            tenant_id=tenant_id,
            name=name,
            location=location,
            capacity_litres=capacity_litres,
            current_stock_litres=0,
            status="ACTIVE",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        ).returning(Terminal)
        result = await session.execute(stmt)
        await session.commit()
        return result.scalar_one()

    async def get_terminal(self, session: AsyncSession, tenant_id: UUID, terminal_id: UUID) -> Terminal:
        stmt = select(Terminal).where(Terminal.id == terminal_id, Terminal.tenant_id == tenant_id)
        result = await session.execute(stmt)
        terminal = result.scalar_one_or_none()
        if not terminal:
            raise NotFoundError("Terminal not found")
        return terminal

    async def list_terminals(self, session: AsyncSession, tenant_id: UUID) -> List[Terminal]:
        stmt = select(Terminal).where(Terminal.tenant_id == tenant_id)
        result = await session.execute(stmt)
        return result.scalars().all()

    async def update_terminal_stock(self, session: AsyncSession, tenant_id: UUID, terminal_id: UUID, delta_litres: float) -> Terminal:
        terminal = await self.get_terminal(session, tenant_id, terminal_id)
        new_stock = float(terminal.current_stock_litres) + delta_litres
        if new_stock < 0:
            raise LogisticsError("Insufficient stock in terminal")
        stmt = (
            update(Terminal)
            .where(Terminal.id == terminal_id, Terminal.tenant_id == tenant_id)
            .values(current_stock_litres=new_stock, updated_at=datetime.utcnow())
            .returning(Terminal)
        )
        result = await session.execute(stmt)
        await session.commit()
        return result.scalar_one()

    # ---------- Vehicle ----------
    async def create_vehicle(self, session: AsyncSession, tenant_id: UUID, registration_no: str, vtype: str, capacity_litres: float) -> Vehicle:
        stmt = insert(Vehicle).values(
            tenant_id=tenant_id,
            registration_no=registration_no,
            type=vtype,
            capacity_litres=capacity_litres,
            status="AVAILABLE",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        ).returning(Vehicle)
        result = await session.execute(stmt)
        await session.commit()
        return result.scalar_one()

    async def list_vehicles(self, session: AsyncSession, tenant_id: UUID) -> List[Vehicle]:
        stmt = select(Vehicle).where(Vehicle.tenant_id == tenant_id)
        result = await session.execute(stmt)
        return result.scalars().all()

    # ---------- Trip ----------
    async def schedule_trip(
        self,
        session: AsyncSession,
        tenant_id: UUID,
        vehicle_id: Optional[UUID],
        origin_node_id: Optional[UUID],
        destination_node_id: Optional[UUID],
        scheduled_start: datetime,
        scheduled_end: datetime,
    ) -> Trip:
        stmt = insert(Trip).values(
            tenant_id=tenant_id,
            vehicle_id=vehicle_id,
            origin_node_id=origin_node_id,
            destination_node_id=destination_node_id,
            scheduled_start=scheduled_start,
            scheduled_end=scheduled_end,
            status="SCHEDULED",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        ).returning(Trip)
        result = await session.execute(stmt)
        await session.commit()
        return result.scalar_one()

    async def get_trip(self, session: AsyncSession, tenant_id: UUID, trip_id: UUID) -> Trip:
        stmt = select(Trip).where(Trip.id == trip_id, Trip.tenant_id == tenant_id)
        result = await session.execute(stmt)
        trip = result.scalar_one_or_none()
        if not trip:
            raise NotFoundError("Trip not found")
        return trip

    async def list_trips(self, session: AsyncSession, tenant_id: UUID) -> List[Trip]:
        stmt = select(Trip).where(Trip.tenant_id == tenant_id)
        result = await session.execute(stmt)
        return result.scalars().all()

    # ---------- Seal ----------
    async def issue_seal(self, session: AsyncSession, tenant_id: UUID, trip_id: UUID, seal_code: str) -> Seal:
        # Ensure trip belongs to tenant
        await self.get_trip(session, tenant_id, trip_id)
        stmt = insert(Seal).values(
            tenant_id=tenant_id,
            trip_id=trip_id,
            seal_code=seal_code,
            issued_at=datetime.utcnow(),
            status="ISSUED",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        ).returning(Seal)
        result = await session.execute(stmt)
        await session.commit()
        return result.scalar_one()

    # ---------- DeliveryProof ----------
    async def add_delivery_proof(self, session: AsyncSession, tenant_id: UUID, trip_id: UUID, photo_path: str, verified_by: Optional[UUID] = None) -> DeliveryProof:
        await self.get_trip(session, tenant_id, trip_id)
        stmt = insert(DeliveryProof).values(
            tenant_id=tenant_id,
            trip_id=trip_id,
            photo_path=photo_path,
            timestamp=datetime.utcnow(),
            verified_by=verified_by,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        ).returning(DeliveryProof)
        result = await session.execute(stmt)
        await session.commit()
        return result.scalar_one()

    # ---------- TransitLoss ----------
    async def record_transit_loss(self, session: AsyncSession, tenant_id: UUID, trip_id: UUID, loss_litres: float, reason: Optional[str] = None) -> TransitLoss:
        await self.get_trip(session, tenant_id, trip_id)
        stmt = insert(TransitLoss).values(
            tenant_id=tenant_id,
            trip_id=trip_id,
            loss_litres=loss_litres,
            reason=reason,
            recorded_at=datetime.utcnow(),
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        ).returning(TransitLoss)
        result = await session.execute(stmt)
        await session.commit()
        return result.scalar_one()
