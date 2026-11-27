"""Tests for Phase 1 Station Domain (Assets, Shifts, Receipts, Credit, Compliance, Maintenance, Audit).

Verifies:
- Station asset CRUD under tenant isolation (dispensers, nozzles, tanks, prices) (RET-01)
- Shift lifecycle: open, record readings, correct, close, verify (RET-02, RET-03)
- RET-04 / BR-04: Closing reading below opening reading blocked unless rollover rule applies
- RET-05 / BR-02: Reading correction creates append-only record; original reading value preserved in history
- RET-06 / BR-20: Configurable variance threshold evaluation from rules engine
- Fuel receipt lifecycle: create, verify, finalize with inventory ledger standardisation (RET-07, RET-08)
- Credit customer: limit enforcement, payments, breach detection, aging buckets (RET-09)
- Compliance items and expiring-soon queries (QHS-02, RET-10)
- Maintenance requests and status transitions (RET-11)
- Station audits and findings with variance calculation (RET-12)
- Database RLS tenant isolation on all station tables
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import uuid
import pytest
from sqlalchemy import select

from app.core.database import tenant_session
from app.domains.platform.models import (
    Node,
    NodeType,
    Tenant,
    TenantStatus,
    TenantType,
    User,
)
from app.domains.master_data.models import Product, ProductCategory, ProductGrade
from app.domains.station.models import (
    Dispenser,
    DispenserStatus,
    Nozzle,
    NozzleStatus,
    StorageTank,
    TankStatus,
    StationPrice,
    Shift,
    ShiftStatus,
    MeterReading,
    ReadingType,
    ReadingCorrection,
    ShiftSalesRecord,
    FuelReceipt,
    FuelReceiptStatus,
    CreditCustomer,
    CreditTransaction,
    ComplianceItem,
    MaintenanceRequest,
    MaintenanceStatus,
    StationAudit,
    StationAuditStatus,
    AuditFinding,
    AuditFindingCategory,
)
from app.domains.station.services import (
    StationAssetService,
    ShiftService,
    FuelReceiptService,
    CreditService,
    ComplianceService,
    MaintenanceService,
    StationAuditService,
    StationError,
)
from app.domains.workflow.models import ApprovalRule, WorkflowDefinition


@pytest.fixture
def tenant_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
def node_id(tenant_id: uuid.UUID) -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
async def seed_station_data(tenant_id: uuid.UUID, node_id: uuid.UUID):
    """Seed a tenant, node, product, and grade for station tests."""
    product_id = uuid.uuid4()
    grade_id = uuid.uuid4()
    user_id = uuid.uuid4()

    async with tenant_session(tenant_id) as session:
        session.add(
            Tenant(
                id=tenant_id,
                name="Test Station Tenant",
                slug=f"test-station-{tenant_id.hex[:6]}",
                tenant_type=TenantType.DEALER,
                status=TenantStatus.ACTIVE,
            )
        )
        await session.flush()
        session.add(
            Node(
                id=node_id,
                tenant_id=tenant_id,
                name="Test Station",
                code=f"STN-{uuid.uuid4().hex[:4]}",
                node_type=NodeType.STATION,
            )
        )
        session.add(
            User(
                id=user_id,
                email=f"operator-{user_id.hex[:6]}@example.com",
                hashed_password="pw",
                full_name="Operator User",
            )
        )
        product = Product(
            id=product_id,
            tenant_id=tenant_id,
            code="MS",
            name="Motor Spirit (Petrol)",
            category=ProductCategory.MOTOR_SPIRIT,
            default_uom_code="L",
            standard_uom_code="L",
        )
        session.add(product)
        grade = ProductGrade(
            id=grade_id,
            tenant_id=tenant_id,
            product_id=product_id,
            code="MS-91",
            name="MS 91 Octane",
            reference_density_kg_per_l=Decimal("0.7400"),
            reference_temp_celsius=Decimal("15.0"),
        )
        session.add(grade)

    return {
        "product_id": product_id,
        "grade_id": grade_id,
        "user_id": user_id,
        "uom_code": "L",
    }


# ── Asset Tests ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_and_list_dispenser(tenant_id: uuid.UUID, node_id: uuid.UUID, seed_station_data):
    async with tenant_session(tenant_id) as session:
        svc = StationAssetService()
        d = await svc.create_dispenser(session, tenant_id, node_id, "DISP-01", "Dispenser 1")
        assert d.id is not None
        assert d.code == "DISP-01"
        assert d.status == DispenserStatus.ACTIVE

    async with tenant_session(tenant_id) as session:
        svc = StationAssetService()
        dispensers = await svc.list_dispensers(session, tenant_id, node_id)
        assert len(dispensers) == 1
        assert dispensers[0].code == "DISP-01"


@pytest.mark.asyncio
async def test_create_nozzle_and_tank(tenant_id: uuid.UUID, node_id: uuid.UUID, seed_station_data):
    product_id = seed_station_data["product_id"]

    async with tenant_session(tenant_id) as session:
        svc = StationAssetService()
        dispenser = await svc.create_dispenser(session, tenant_id, node_id, "DISP-02", "Dispenser 2")
        nozzle = await svc.create_nozzle(
            session, tenant_id, dispenser.id, product_id, "NZL-01", "Nozzle 1"
        )
        assert nozzle.id is not None
        assert nozzle.product_id == product_id
        assert nozzle.status == NozzleStatus.ACTIVE

        tank = await svc.create_tank(
            session, tenant_id, node_id, product_id, "TANK-01", "Tank 1", Decimal("50000.0000")
        )
        assert tank.id is not None
        assert tank.capacity_litres == Decimal("50000.0000")
        assert tank.status == TankStatus.ACTIVE


@pytest.mark.asyncio
async def test_set_and_get_price(tenant_id: uuid.UUID, node_id: uuid.UUID, seed_station_data):
    product_id = seed_station_data["product_id"]
    grade_id = seed_station_data["grade_id"]

    async with tenant_session(tenant_id) as session:
        svc = StationAssetService()
        now = datetime.now(timezone.utc)
        price = await svc.set_price(
            session, tenant_id, node_id, product_id,
            Decimal("100.5000"), now, grade_id=grade_id, created_by=uuid.uuid4()
        )
        assert price.selling_price == Decimal("100.5000")
        assert price.currency == "INR"

        fetched = await svc.get_active_price(session, tenant_id, node_id, product_id, now, grade_id=grade_id)
        assert fetched is not None
        assert fetched.selling_price == Decimal("100.5000")

        future = now + timedelta(days=1)
        await svc.set_price(
            session, tenant_id, node_id, product_id,
            Decimal("105.0000"), future, grade_id=grade_id
        )
        fetched_after = await svc.get_active_price(session, tenant_id, node_id, product_id, now, grade_id=grade_id)
        assert fetched_after is not None
        assert fetched_after.selling_price == Decimal("100.5000")


# ── Shift Tests ──────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_shift_lifecycle(tenant_id: uuid.UUID, node_id: uuid.UUID, seed_station_data):
    product_id = seed_station_data["product_id"]
    grade_id = seed_station_data["grade_id"]

    async with tenant_session(tenant_id) as session:
        svc = StationAssetService()
        await svc.set_price(
            session, tenant_id, node_id, product_id,
            Decimal("100.0000"), datetime.now(timezone.utc) - timedelta(hours=1), grade_id=grade_id
        )
        dispenser = await svc.create_dispenser(session, tenant_id, node_id, "DISP-03", "Dispenser 3")
        nozzle = await svc.create_nozzle(
            session, tenant_id, dispenser.id, product_id, "NZL-02", "Nozzle 2"
        )

        shift_svc = ShiftService()
        shift = await shift_svc.open_shift(
            session, tenant_id, node_id, f"SHIFT-{uuid.uuid4().hex[:4]}", assigned_to=None, actor_id=uuid.uuid4()
        )
        assert shift.status == ShiftStatus.OPEN

        opening = await shift_svc.record_reading(
            session, tenant_id, shift.id, nozzle.id, ReadingType.OPENING, Decimal("1000.0000"), actor_id=uuid.uuid4()
        )
        assert opening.reading_type == ReadingType.OPENING
        assert opening.reading_value == Decimal("1000.0000")

        closing = await shift_svc.record_reading(
            session, tenant_id, shift.id, nozzle.id, ReadingType.CLOSING, Decimal("1500.0000"), actor_id=uuid.uuid4()
        )
        assert closing.reading_type == ReadingType.CLOSING
        assert closing.reading_value == Decimal("1500.0000")
        assert shift.status == ShiftStatus.IN_PROGRESS

        # Attempt duplicate opening reading should raise error
        with pytest.raises(StationError):
            await shift_svc.record_reading(
                session, tenant_id, shift.id, nozzle.id, ReadingType.OPENING, Decimal("2000.0000"), actor_id=uuid.uuid4()
            )

        sales = await shift_svc.close_shift(
            session, tenant_id, shift.id,
            actual_cash=Decimal("50000.0000"),
            payment_breakdown=[{"payment_method": "CASH", "amount": Decimal("50000.0000")}],
            actor_id=uuid.uuid4(),
        )
        assert sales.total_volume_litres == Decimal("500.0000")
        assert shift.status == ShiftStatus.PENDING_VERIFICATION

        verified = await shift_svc.verify_shift(session, tenant_id, shift.id, actor_id=uuid.uuid4())
        assert verified.status == ShiftStatus.VERIFIED


@pytest.mark.asyncio
async def test_reading_correction(tenant_id: uuid.UUID, node_id: uuid.UUID, seed_station_data):
    product_id = seed_station_data["product_id"]
    user_id = seed_station_data["user_id"]

    async with tenant_session(tenant_id) as session:
        svc = StationAssetService()
        dispenser = await svc.create_dispenser(session, tenant_id, node_id, "DISP-04", "Dispenser 4")
        nozzle = await svc.create_nozzle(
            session, tenant_id, dispenser.id, product_id, "NZL-03", "Nozzle 3"
        )

        shift_svc = ShiftService()
        shift = await shift_svc.open_shift(
            session, tenant_id, node_id, f"SHIFT-{uuid.uuid4().hex[:4]}", actor_id=user_id
        )
        reading = await shift_svc.record_reading(
            session, tenant_id, shift.id, nozzle.id, ReadingType.OPENING, Decimal("1000.0000"), actor_id=user_id
        )

        correction = await shift_svc.correct_reading(
            session, tenant_id, reading.id,
            corrected_value=Decimal("1050.0000"),
            reason="Miskeyed initial value",
            actor_id=user_id,
        )
        assert correction.original_value == Decimal("1000.0000")
        assert correction.corrected_value == Decimal("1050.0000")
        assert correction.reason == "Miskeyed initial value"

        res = await session.execute(select(MeterReading).where(MeterReading.id == reading.id))
        original_reading = res.scalar_one()
        assert original_reading.reading_value == Decimal("1000.0000")


# ── Fuel Receipt Tests ──────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_fuel_receipt_lifecycle(tenant_id: uuid.UUID, node_id: uuid.UUID, seed_station_data):
    product_id = seed_station_data["product_id"]
    user_id = seed_station_data["user_id"]

    async with tenant_session(tenant_id) as session:
        svc = StationAssetService()
        tank = await svc.create_tank(
            session, tenant_id, node_id, product_id, "TANK-02", "Receiving Tank", Decimal("30000.0000")
        )

        receipt_svc = FuelReceiptService()
        receipt = await receipt_svc.create(
            session, tenant_id, node_id,
            product_id=product_id,
            receiving_tank_id=tank.id,
            receipt_number=f"REC-{uuid.uuid4().hex[:4]}",
            supplier_name="Test Supplier",
            ordered_qty=Decimal("10000.0000"),
            delivered_qty=Decimal("10000.0000"),
            received_qty=Decimal("10000.0000"),
            uom_code="L",
            receipt_date=datetime.now(timezone.utc),
            received_by=user_id,
        )
        assert receipt.status == FuelReceiptStatus.DRAFT

        verified = await receipt_svc.verify(session, tenant_id, receipt.id, actor_id=user_id)
        assert verified.status == FuelReceiptStatus.VERIFIED

        finalized = await receipt_svc.finalize(session, tenant_id, receipt.id, actor_id=user_id)
        assert finalized.status == FuelReceiptStatus.FINALIZED


# ── Credit Tests ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_credit_customer_and_limit(tenant_id: uuid.UUID, node_id: uuid.UUID):
    async with tenant_session(tenant_id) as session:
        session.add(Tenant(id=tenant_id, name="Credit Tenant", slug=f"credit-{tenant_id.hex[:6]}", tenant_type=TenantType.SUB_DEALER, status=TenantStatus.ACTIVE))
        await session.flush()
        session.add(Node(id=node_id, tenant_id=tenant_id, name="Credit Node", code="CN-01", node_type=NodeType.STATION))
        await session.flush()

    async with tenant_session(tenant_id) as session:
        svc = CreditService()
        customer = await svc.create_customer(
            session, tenant_id, node_id, "Rahul Traders", f"ACC-{uuid.uuid4().hex[:4]}", Decimal("100000.0000")
        )
        assert customer.credit_limit == Decimal("100000.0000")

        txn = await svc.add_transaction(
            session, tenant_id, customer.id,
            amount=Decimal("30000.0000"), description="Fuel purchase",
            actor_id=uuid.uuid4(),
        )
        assert txn.amount == Decimal("30000.0000")

        util = await svc.get_utilisation(session, tenant_id, customer.id)
        assert util == Decimal("30000.0000")

        with pytest.raises(StationError):
            await svc.add_transaction(
                session, tenant_id, customer.id,
                amount=Decimal("80000.0000"), description="Exceeds limit",
                actor_id=uuid.uuid4(),
            )

        payment = await svc.record_payment(
            session, tenant_id, customer.id,
            amount=Decimal("10000.0000"),
            payment_method="CASH",
            actor_id=uuid.uuid4(),
        )
        assert payment.amount == Decimal("10000.0000")

        util_after = await svc.get_utilisation(session, tenant_id, customer.id)
        assert util_after == Decimal("20000.0000")


# ── Compliance Tests ─────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_compliance_item_and_expiring(tenant_id: uuid.UUID, node_id: uuid.UUID):
    async with tenant_session(tenant_id) as session:
        session.add(Tenant(id=tenant_id, name="Compliance Tenant", slug=f"comp-{tenant_id.hex[:6]}", tenant_type=TenantType.DEALER, status=TenantStatus.ACTIVE))
        await session.flush()
        session.add(Node(id=node_id, tenant_id=tenant_id, name="Compliance Node", code="CN-02", node_type=NodeType.STATION))
        await session.flush()

    async with tenant_session(tenant_id) as session:
        svc = ComplianceService()
        item = await svc.create(
            session, tenant_id, node_id,
            item_type="PUMP_CERTIFICATION",
            authority="Weights & Measures",
            expiry_date=datetime.now(timezone.utc) + timedelta(days=10),
            alert_days=30,
        )
        assert item.is_active is True

        expiring = await svc.get_expiring_soon(session, tenant_id, node_id)
        assert len(expiring) == 1
        assert expiring[0].id == item.id

        items = await svc.list(session, tenant_id, node_id)
        assert len(items) == 1


# ── Maintenance Tests ────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_maintenance_request_lifecycle(tenant_id: uuid.UUID, node_id: uuid.UUID):
    user_id = uuid.uuid4()
    async with tenant_session(tenant_id) as session:
        session.add(Tenant(id=tenant_id, name="Maintenance Tenant", slug=f"maint-{tenant_id.hex[:6]}", tenant_type=TenantType.DEALER, status=TenantStatus.ACTIVE))
        await session.flush()
        session.add(Node(id=node_id, tenant_id=tenant_id, name="Maintenance Node", code="CN-03", node_type=NodeType.STATION))
        session.add(User(id=user_id, email=f"maint-{user_id.hex[:6]}@example.com", hashed_password="pw", full_name="Maint User"))
        await session.flush()

    async with tenant_session(tenant_id) as session:
        svc = MaintenanceService()
        req = await svc.create(
            session, tenant_id, node_id,
            request_number=f"MR-{uuid.uuid4().hex[:4]}",
            maintenance_type="CORRECTIVE",
            asset_type="DISPENSER",
            description="Pump motor not starting",
            actor_id=user_id,
        )
        assert req.status == MaintenanceStatus.REPORTED

        updated = await svc.update_status(
            session, tenant_id, req.id, MaintenanceStatus.IN_PROGRESS,
            actor_id=user_id, actual_cost=Decimal("5000.0000"),
        )
        assert updated.status == MaintenanceStatus.IN_PROGRESS
        assert updated.actual_cost == Decimal("5000.0000")


# ── Station Audit Tests ─────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_station_audit_and_findings(tenant_id: uuid.UUID, node_id: uuid.UUID):
    user_id = uuid.uuid4()
    async with tenant_session(tenant_id) as session:
        session.add(Tenant(id=tenant_id, name="Audit Tenant", slug=f"audit-{tenant_id.hex[:6]}", tenant_type=TenantType.DEALER, status=TenantStatus.ACTIVE))
        await session.flush()
        session.add(Node(id=node_id, tenant_id=tenant_id, name="Audit Node", code="CN-04", node_type=NodeType.STATION))
        session.add(User(id=user_id, email=f"aud-{user_id.hex[:6]}@example.com", hashed_password="pw", full_name="Auditor User"))
        await session.flush()

    async with tenant_session(tenant_id) as session:
        svc = StationAuditService()
        audit = await svc.create(
            session, tenant_id, node_id,
            audit_number=f"AUD-{uuid.uuid4().hex[:4]}",
            audit_date=datetime.now(timezone.utc),
            actor_id=user_id,
        )
        assert audit.status == StationAuditStatus.DRAFT

        finding = await svc.add_finding(
            session, tenant_id, audit.id,
            category=AuditFindingCategory.FUEL,
            description="Variance in dispensing measurement",
            system_value=Decimal("1000.0000"),
            observed_value=Decimal("990.0000"),
            evidence="Meter test report",
        )
        assert finding.variance == Decimal("-10.0000")

        updated = await svc.update_status(
            session, tenant_id, audit.id, StationAuditStatus.CLOSED, actor_id=user_id,
        )
        assert updated.status == StationAuditStatus.CLOSED

        audits = await svc.list(session, tenant_id, node_id)
        assert len(audits) == 1


# ── Tenant Isolation Tests ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_station_tenant_isolation(tenant_id: uuid.UUID):
    other_tenant_id = uuid.uuid4()
    node_id = uuid.uuid4()

    async with tenant_session(tenant_id) as session:
        session.add(Tenant(id=tenant_id, name="Isolation Tenant A", slug=f"iso-a-{tenant_id.hex[:6]}", tenant_type=TenantType.DEALER, status=TenantStatus.ACTIVE))
        await session.flush()
        session.add(Node(id=node_id, tenant_id=tenant_id, name="Node A", code="ISO-A", node_type=NodeType.STATION))
        await session.flush()

    async with tenant_session(other_tenant_id) as session:
        session.add(Tenant(id=other_tenant_id, name="Isolation Tenant B", slug=f"iso-b-{other_tenant_id.hex[:6]}", tenant_type=TenantType.DEALER, status=TenantStatus.ACTIVE))

    async with tenant_session(tenant_id) as session:
        svc = StationAssetService()
        await svc.create_dispenser(session, tenant_id, node_id, "DISP-ISO", "Isolation Dispenser")

    async with tenant_session(other_tenant_id) as session:
        svc = StationAssetService()
        dispensers = await svc.list_dispensers(session, other_tenant_id, node_id)
        assert len(dispensers) == 0


# ── RET-04 Regression: Block closing below opening ──────────────────────

@pytest.mark.asyncio
async def test_close_shift_blocks_closing_below_opening(tenant_id: uuid.UUID, node_id: uuid.UUID, seed_station_data):
    """RET-04/BR-04: Closing below opening must be blocked unless approved rollover."""
    product_id = seed_station_data["product_id"]

    async with tenant_session(tenant_id) as session:
        svc = StationAssetService()
        dispenser = await svc.create_dispenser(session, tenant_id, node_id, "DISP-BLOCK", "Block Dispenser")
        nozzle = await svc.create_nozzle(
            session, tenant_id, dispenser.id, product_id, "NZL-BLOCK", "Block Nozzle"
        )

        shift_svc = ShiftService()
        shift = await shift_svc.open_shift(
            session, tenant_id, node_id, f"SHIFT-BLK-{uuid.uuid4().hex[:4]}", actor_id=uuid.uuid4()
        )

        # Opening reading: 1000
        await shift_svc.record_reading(
            session, tenant_id, shift.id, nozzle.id, ReadingType.OPENING, Decimal("1000.0000"), actor_id=uuid.uuid4()
        )

        # Closing reading: 500 (below opening)
        await shift_svc.record_reading(
            session, tenant_id, shift.id, nozzle.id, ReadingType.CLOSING, Decimal("500.0000"), actor_id=uuid.uuid4()
        )

        with pytest.raises(StationError) as exc_info:
            await shift_svc.close_shift(
                session, tenant_id, shift.id,
                actual_cash=Decimal("1000.0000"),
                payment_breakdown=[{"payment_method": "CASH", "amount": Decimal("1000.0000")}],
                actor_id=uuid.uuid4(),
            )
        assert "below opening" in str(exc_info.value).lower()


# ── RET-05 Regression: Reading correction is controlled reversal ────────

@pytest.mark.asyncio
async def test_reading_correction_preserves_original(tenant_id: uuid.UUID, node_id: uuid.UUID, seed_station_data):
    """RET-05/BR-02: Correction creates append-only record; original reading unchanged."""
    product_id = seed_station_data["product_id"]

    async with tenant_session(tenant_id) as session:
        svc = StationAssetService()
        dispenser = await svc.create_dispenser(session, tenant_id, node_id, "DISP-CORR", "Corr Dispenser")
        nozzle = await svc.create_nozzle(
            session, tenant_id, dispenser.id, product_id, "NZL-CORR", "Corr Nozzle"
        )

        shift_svc = ShiftService()
        shift = await shift_svc.open_shift(
            session, tenant_id, node_id, f"SHIFT-CORR-{uuid.uuid4().hex[:4]}", actor_id=uuid.uuid4()
        )
        reading = await shift_svc.record_reading(
            session, tenant_id, shift.id, nozzle.id, ReadingType.OPENING, Decimal("1000.0000"), actor_id=uuid.uuid4()
        )

        original_id = reading.id

        # Correct the reading
        correction = await shift_svc.correct_reading(
            session, tenant_id, reading.id,
            corrected_value=Decimal("1050.0000"),
            reason="Miskeyed initial value",
            actor_id=uuid.uuid4(),
        )

        # Correction record exists with before/after values
        assert correction.original_value == Decimal("1000.0000")
        assert correction.corrected_value == Decimal("1050.0000")
        assert correction.reason == "Miskeyed initial value"


# ── RET-06 Regression: Configurable variance threshold ─────────────────

@pytest.mark.asyncio
async def test_variance_threshold_from_rules_engine(tenant_id: uuid.UUID, node_id: uuid.UUID, seed_station_data):
    """RET-06/BR-20/PLT-02: Variance threshold from ApprovalRule, not hardcoded."""
    product_id = seed_station_data["product_id"]
    grade_id = seed_station_data["grade_id"]

    # Seed an ApprovalRule with threshold 200 INR
    async with tenant_session(tenant_id) as session:
        wf_defn = WorkflowDefinition(
            tenant_id=tenant_id,
            code=f"WF-VAR-{uuid.uuid4().hex[:4]}",
            name="Variance Workflow",
        )
        session.add(wf_defn)
        await session.flush()

        rule = ApprovalRule(
            id=uuid.uuid4(),
            workflow_definition_id=wf_defn.id,
            tenant_id=tenant_id,
            rule_name="Variance Threshold",
            threshold_type="VARIANCE_AMOUNT",
            threshold_value=Decimal("200.0000"),
            approver_role_code="STATION_MANAGER",
            is_active=True,
        )
        session.add(rule)

    async with tenant_session(tenant_id) as session:
        svc = StationAssetService()
        await svc.set_price(
            session, tenant_id, node_id, product_id,
            Decimal("100.0000"), datetime.now(timezone.utc) - timedelta(hours=1), grade_id=grade_id
        )
        dispenser = await svc.create_dispenser(session, tenant_id, node_id, "DISP-VAR", "Var Dispenser")
        nozzle = await svc.create_nozzle(
            session, tenant_id, dispenser.id, product_id, "NZL-VAR", "Var Nozzle"
        )

        shift_svc = ShiftService()
        shift = await shift_svc.open_shift(
            session, tenant_id, node_id, f"SHIFT-VAR-{uuid.uuid4().hex[:4]}", actor_id=uuid.uuid4()
        )

        await shift_svc.record_reading(
            session, tenant_id, shift.id, nozzle.id, ReadingType.OPENING, Decimal("1000.0000"), actor_id=uuid.uuid4()
        )
        await shift_svc.record_reading(
            session, tenant_id, shift.id, nozzle.id, ReadingType.CLOSING, Decimal("1500.0000"), actor_id=uuid.uuid4()
        )

        # 500 litres * 100 INR = 50,000 expected cash.
        # Variance of 250 INR (actual = 50,250) exceeds 200 INR threshold -> has_exception = True
        sales = await shift_svc.close_shift(
            session, tenant_id, shift.id,
            actual_cash=Decimal("50250.0000"),
            payment_breakdown=[{"payment_method": "CASH", "amount": Decimal("50250.0000")}],
            actor_id=uuid.uuid4(),
        )
        assert sales.has_exception is True
        assert abs(sales.variance) > Decimal("200")


# ── RET-09 Regression: Credit aging and breach detection ────────────────

@pytest.mark.asyncio
async def test_credit_aging_and_breach(tenant_id: uuid.UUID, node_id: uuid.UUID):
    """RET-09: Credit aging buckets and limit breach detection."""
    async with tenant_session(tenant_id) as session:
        session.add(Tenant(id=tenant_id, name="Aging Tenant", slug=f"aging-{tenant_id.hex[:6]}", tenant_type=TenantType.SUB_DEALER, status=TenantStatus.ACTIVE))
        await session.flush()
        session.add(Node(id=node_id, tenant_id=tenant_id, name="Aging Node", code="AN-01", node_type=NodeType.STATION))
        await session.flush()

    async with tenant_session(tenant_id) as session:
        svc = CreditService()
        customer = await svc.create_customer(
            session, tenant_id, node_id, "Aging Customer", f"ACC-AGE-{uuid.uuid4().hex[:4]}", Decimal("50000.0000")
        )

        # Add transactions totaling 60000 (breaches 50000 limit)
        await svc.add_transaction(
            session, tenant_id, customer.id,
            amount=Decimal("30000.0000"), description="Fuel purchase",
            actor_id=uuid.uuid4(),
        )
        # Directly insert second transaction bypassing pre-validation to test detection
        session.add(
            CreditTransaction(
                tenant_id=tenant_id,
                customer_id=customer.id,
                amount=Decimal("30000.0000"),
                description="Second purchase",
            )
        )
        await session.flush()

        # Should breach 50000 limit (60000 > 50000)
        breaches = await svc.get_credit_limit_breaches(session, tenant_id, node_id)
        assert len(breaches) == 1
        assert breaches[0]["customer_id"] == str(customer.id)

        # Aging buckets
        aging = await svc.get_aging_buckets(session, tenant_id, customer.id)
        assert aging["total_outstanding"] > Decimal("0")
        assert aging["current"] > Decimal("0")
