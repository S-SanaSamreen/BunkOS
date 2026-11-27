"""Idempotent Phase 4 Supply & Logistics demo seeder."""

import asyncio
from datetime import datetime, timedelta, timezone
import sys
import uuid

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy import select

from app.core.database import tenant_session
import app.domains.platform.models  # noqa: F401
from app.domains.master_data.models import Product
from app.domains.platform.models import Node, NodeType
from app.domains.log.models import (
    TerminalLoading,
    TankerTripOrder,
    CustodyTransferRecord,
    TransitLossRecord,
    LoadingStatus,
    TripStatus,
    TransferOutcome,
)

DEMO_TENANT_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")


async def seed_phase4():
    print("🌱 Seeding Phase 4 Supply & Logistics demo data...\n")

    async with tenant_session(DEMO_TENANT_ID) as session:
        # Check if already seeded
        existing = (
            await session.execute(
                select(TerminalLoading).where(
                    TerminalLoading.tenant_id == DEMO_TENANT_ID,
                    TerminalLoading.loading_number == "TL-2026-001",
                )
            )
        ).scalar_one_or_none()

        if existing:
            print("  ✓ Phase 4 Supply & Logistics demo data already seeded.")
            return

        # Fetch product
        hsd = (
            await session.execute(
                select(Product).where(Product.tenant_id == DEMO_TENANT_ID)
            )
        ).scalars().first()
        prod_id = hsd.id if hsd else uuid.uuid4()

        # Fetch terminal & station nodes
        nodes_res = await session.execute(
            select(Node).where(Node.tenant_id == DEMO_TENANT_ID)
        )
        nodes = list(nodes_res.scalars().all())
        terminal_node = next((n for n in nodes if n.node_type in (NodeType.TERMINAL, NodeType.DEPOT)), None)
        station_node = next((n for n in nodes if n.node_type == NodeType.STATION), None)

        terminal_id = terminal_node.id if terminal_node else (nodes[0].id if nodes else uuid.uuid4())
        station_id = station_node.id if station_node else (nodes[-1].id if nodes else uuid.uuid4())

        now = datetime.now(timezone.utc)

        # 1. Completed delivery with normal loss (within PESO 0.5% limit)
        ld1 = TerminalLoading(
            id=uuid.uuid4(),
            tenant_id=DEMO_TENANT_ID,
            loading_number="TL-2026-001",
            terminal_node_id=terminal_id,
            product_id=prod_id,
            loaded_qty_kl=24.0,
            density_at_loading=0.8320,
            vehicle_number="KA-01-AB-1234",
            driver_name="Ramesh Kumar",
            driver_license="DL-KA-2018-09182",
            loading_date=now - timedelta(days=2),
            seal_number="SEAL-987101",
            status=LoadingStatus.COMPLETED,
            created_by=DEMO_TENANT_ID,
            created_at=now - timedelta(days=2),
            updated_at=now - timedelta(days=2),
        )
        session.add(ld1)
        await session.flush()

        trip1 = TankerTripOrder(
            id=uuid.uuid4(),
            tenant_id=DEMO_TENANT_ID,
            trip_number="TRIP-2026-001",
            loading_id=ld1.id,
            destination_node_id=station_id,
            planned_qty_kl=24.0,
            dispatched_qty_kl=24.0,
            origin_location="Mangalore Coastal Petroleum Terminal",
            destination_location="Apex Highway Plaza NH-48",
            estimated_arrival=now - timedelta(days=1, hours=18),
            actual_departure=now - timedelta(days=2),
            actual_arrival=now - timedelta(days=1, hours=19),
            status=TripStatus.DELIVERED,
            dispatcher_id=DEMO_TENANT_ID,
            dispatch_notes="Standard route via NH-48 toll plaza. All seals inspected.",
            created_at=now - timedelta(days=2),
            updated_at=now - timedelta(days=1, hours=19),
        )
        session.add(trip1)
        await session.flush()

        ct1 = CustodyTransferRecord(
            id=uuid.uuid4(),
            tenant_id=DEMO_TENANT_ID,
            transfer_number="CT-2026-001",
            trip_id=trip1.id,
            receiving_node_id=station_id,
            received_qty_kl=23.95,
            density_at_receipt=0.8318,
            temperature_celsius=29.2,
            outcome=TransferOutcome.ACCEPTED,
            received_by=DEMO_TENANT_ID,
            transfer_date=now - timedelta(days=1, hours=19),
            seal_intact=True,
            created_at=now - timedelta(days=1, hours=19),
        )
        session.add(ct1)
        await session.flush()

        tl1 = TransitLossRecord(
            id=uuid.uuid4(),
            tenant_id=DEMO_TENANT_ID,
            custody_id=ct1.id,
            loaded_qty_kl=24.0,
            received_qty_kl=23.95,
            loss_qty_kl=0.05,
            loss_pct=0.2083,
            allowable_loss_pct=0.5,
            is_excess=False,
            investigation_notes=None,
            created_at=now - timedelta(days=1, hours=19),
        )
        session.add(tl1)

        # 2. Active Trip: IN_TRANSIT
        ld2 = TerminalLoading(
            id=uuid.uuid4(),
            tenant_id=DEMO_TENANT_ID,
            loading_number="TL-2026-002",
            terminal_node_id=terminal_id,
            product_id=prod_id,
            loaded_qty_kl=20.0,
            density_at_loading=0.8335,
            vehicle_number="MH-12-CD-5678",
            driver_name="Anil Verma",
            driver_license="DL-MH-2019-44551",
            loading_date=now - timedelta(hours=6),
            seal_number="SEAL-987102",
            status=LoadingStatus.COMPLETED,
            created_by=DEMO_TENANT_ID,
            created_at=now - timedelta(hours=6),
            updated_at=now - timedelta(hours=6),
        )
        session.add(ld2)
        await session.flush()

        trip2 = TankerTripOrder(
            id=uuid.uuid4(),
            tenant_id=DEMO_TENANT_ID,
            trip_number="TRIP-2026-002",
            loading_id=ld2.id,
            destination_node_id=station_id,
            planned_qty_kl=20.0,
            dispatched_qty_kl=20.0,
            origin_location="Mangalore Coastal Petroleum Terminal",
            destination_location="Apex Highway Plaza NH-48",
            estimated_arrival=now + timedelta(hours=3),
            actual_departure=now - timedelta(hours=5),
            status=TripStatus.IN_TRANSIT,
            dispatcher_id=DEMO_TENANT_ID,
            dispatch_notes="GPS tracker pinging actively at Waypoint 4 (Mile 120).",
            created_at=now - timedelta(hours=6),
            updated_at=now - timedelta(hours=5),
        )
        session.add(trip2)

        # 3. Scheduled Loading: PENDING at gantry
        ld3 = TerminalLoading(
            id=uuid.uuid4(),
            tenant_id=DEMO_TENANT_ID,
            loading_number="TL-2026-003",
            terminal_node_id=terminal_id,
            product_id=prod_id,
            loaded_qty_kl=18.0,
            density_at_loading=0.8340,
            vehicle_number="DL-01-EF-9012",
            driver_name="Deepak Rao",
            driver_license="DL-DL-2021-99887",
            loading_date=now,
            seal_number="SEAL-987103",
            status=LoadingStatus.PENDING,
            created_by=DEMO_TENANT_ID,
            created_at=now,
            updated_at=now,
        )
        session.add(ld3)

        # 4. Historical Delivery with Excess Loss (Flagged for investigation)
        ld0 = TerminalLoading(
            id=uuid.uuid4(),
            tenant_id=DEMO_TENANT_ID,
            loading_number="TL-2026-000",
            terminal_node_id=terminal_id,
            product_id=prod_id,
            loaded_qty_kl=20.0,
            density_at_loading=0.8350,
            vehicle_number="KA-04-TR-9999",
            driver_name="Suresh Yadav",
            driver_license="DL-KA-2017-33441",
            loading_date=now - timedelta(days=4),
            seal_number="SEAL-987099",
            status=LoadingStatus.COMPLETED,
            created_by=DEMO_TENANT_ID,
            created_at=now - timedelta(days=4),
            updated_at=now - timedelta(days=4),
        )
        session.add(ld0)
        await session.flush()

        trip0 = TankerTripOrder(
            id=uuid.uuid4(),
            tenant_id=DEMO_TENANT_ID,
            trip_number="TRIP-2026-000",
            loading_id=ld0.id,
            destination_node_id=station_id,
            planned_qty_kl=20.0,
            dispatched_qty_kl=20.0,
            origin_location="Mangalore Coastal Petroleum Terminal",
            destination_location="Apex Highway Plaza NH-48",
            estimated_arrival=now - timedelta(days=3),
            actual_departure=now - timedelta(days=4),
            actual_arrival=now - timedelta(days=3),
            status=TripStatus.DELIVERED,
            created_at=now - timedelta(days=4),
            updated_at=now - timedelta(days=3),
        )
        session.add(trip0)
        await session.flush()

        ct0 = CustodyTransferRecord(
            id=uuid.uuid4(),
            tenant_id=DEMO_TENANT_ID,
            transfer_number="CT-2026-000",
            trip_id=trip0.id,
            receiving_node_id=station_id,
            received_qty_kl=19.70,  # 0.30 KL loss = 1.5%
            density_at_receipt=0.8340,
            temperature_celsius=31.0,
            outcome=TransferOutcome.PARTIAL,
            rejection_reason="Excess shortage observed on dip calibration check.",
            received_by=DEMO_TENANT_ID,
            transfer_date=now - timedelta(days=3),
            seal_intact=False,
            created_at=now - timedelta(days=3),
        )
        session.add(ct0)
        await session.flush()

        tl0 = TransitLossRecord(
            id=uuid.uuid4(),
            tenant_id=DEMO_TENANT_ID,
            custody_id=ct0.id,
            loaded_qty_kl=20.0,
            received_qty_kl=19.70,
            loss_qty_kl=0.30,
            loss_pct=1.5,
            allowable_loss_pct=0.5,
            is_excess=True,
            investigation_notes="Carrier liability formal notice issued to Transporter for 300L unapproved shortage.",
            created_at=now - timedelta(days=3),
        )
        session.add(tl0)

        await session.commit()
        print("  ✓ Created 4 Terminal Loadings (TL-000, TL-001, TL-002, TL-003)")
        print("  ✓ Created 3 Tanker Trip Orders (TRIP-000 DELIVERED, TRIP-001 DELIVERED, TRIP-002 IN_TRANSIT)")
        print("  ✓ Created 2 Custody Transfers & Transit Loss Records (Normal 0.21% + Excess 1.50% loss)")


if __name__ == "__main__":
    asyncio.run(seed_phase4())
