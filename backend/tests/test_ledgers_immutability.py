"""Tests for quantity and financial ledgers, custody transfers, and immutability guarantees.

Validates:
- SRS §2.4, §7 (BR-01, BR-02, BR-06, BR-11, BR-12, BR-18), §8, §14
- Task 0.6 acceptance criteria:
  * Physical inventory movements standardizing to base units (BR-12)
  * Custody transfer tracking between nodes (BR-11)
  * Balanced double-entry financial journals succeed
  * Unbalanced journals rejected
  * Database-level immutability: UPDATE/DELETE blocked on ledger records
  * Append-only reversal entries referencing original transaction
  * Multi-tenant RLS isolation on ledger tables
"""

from decimal import Decimal
import uuid
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import tenant_session
from app.domains.ledgers.models import EntryType, InventoryEventType, JournalStatus
from app.domains.ledgers.services import (
    FinancialLedgerService,
    InventoryLedgerService,
    LedgerError,
    UnbalancedJournalError,
)
from app.domains.master_data.models import Product, ProductCategory
from app.domains.platform.models import Node, NodeType, Tenant, TenantType


@pytest.fixture
async def ledger_env():
    """Sets up a tenant, nodes, and product for ledger testing."""
    tenant_id = uuid.uuid4()
    source_node_id = uuid.uuid4()
    dest_node_id = uuid.uuid4()
    product_id = uuid.uuid4()

    async with tenant_session(tenant_id) as session:
        t = Tenant(id=tenant_id, name="Ledger Test Tenant", slug=f"ledger-{tenant_id.hex[:6]}", tenant_type=TenantType.DEALER)
        session.add(t)
        await session.flush()

        source_node = Node(
            id=source_node_id,
            tenant_id=tenant_id,
            name="Depot Terminal A",
            code=f"DEP-{uuid.uuid4().hex[:4]}",
            node_type=NodeType.TERMINAL,
        )
        dest_node = Node(
            id=dest_node_id,
            tenant_id=tenant_id,
            name="Retail Outlet B",
            code=f"RET-{uuid.uuid4().hex[:4]}",
            node_type=NodeType.STATION,
        )
        product = Product(
            id=product_id,
            tenant_id=tenant_id,
            code="HSD",
            name="High Speed Diesel",
            category=ProductCategory.HIGH_SPEED_DIESEL,
            default_uom_code="L",
            standard_uom_code="L",
        )
        session.add_all([source_node, dest_node, product])

    return {
        "tenant_id": tenant_id,
        "source_node_id": source_node_id,
        "dest_node_id": dest_node_id,
        "product_id": product_id,
    }


@pytest.mark.asyncio
async def test_inventory_movement_and_uom_standardization(ledger_env):
    """Verifies inventory movements are recorded and standardized to base UoM (BR-12)."""
    tenant_id = ledger_env["tenant_id"]
    service = InventoryLedgerService()

    entry_id = None
    async with tenant_session(tenant_id) as session:
        # Move 5 Kilolitres of HSD
        entry = await service.record_movement(
            session=session,
            tenant_id=tenant_id,
            node_id=ledger_env["source_node_id"],
            product_id=ledger_env["product_id"],
            event_type=InventoryEventType.RECEIPT,
            quantity=Decimal("5.0"),
            uom_code="KL",
            source_ref="INV-REC-001",
            batch_id="BATCH-2026-X1",
        )
        entry_id = entry.id
        assert entry.original_quantity == Decimal("5.0000")
        assert entry.original_uom == "KL"
        # 5 KL = 5000 Litres
        assert entry.standardized_quantity == Decimal("5000.0000")
        assert entry.standardized_uom == "L"
        assert entry.conversion_factor == Decimal("1000.00000000")

    assert entry_id is not None


@pytest.mark.asyncio
async def test_custody_transfer_recording(ledger_env):
    """Verifies custody transfer tracking between physical nodes with quality spec ref (BR-11)."""
    tenant_id = ledger_env["tenant_id"]
    service = InventoryLedgerService()

    async with tenant_session(tenant_id) as session:
        transfer = await service.record_custody_transfer(
            session=session,
            tenant_id=tenant_id,
            source_node_id=ledger_env["source_node_id"],
            destination_node_id=ledger_env["dest_node_id"],
            product_id=ledger_env["product_id"],
            quantity=Decimal("12.5"),
            uom_code="KL",
            quality_spec_ref="QS-BSVI-2026-09",
        )
        assert transfer.id is not None
        assert transfer.source_node_id == ledger_env["source_node_id"]
        assert transfer.destination_node_id == ledger_env["dest_node_id"]
        assert transfer.standardized_quantity == Decimal("12500.0000")
        assert transfer.quality_spec_ref == "QS-BSVI-2026-09"


@pytest.mark.asyncio
async def test_inventory_reversal_append_only(ledger_env):
    """Verifies inventory reversals append a compensating entry referencing reversal_of_id (BR-02, BR-18)."""
    tenant_id = ledger_env["tenant_id"]
    service = InventoryLedgerService()

    orig_id = None
    # 1. Original movement
    async with tenant_session(tenant_id) as session:
        orig = await service.record_movement(
            session=session,
            tenant_id=tenant_id,
            node_id=ledger_env["source_node_id"],
            product_id=ledger_env["product_id"],
            event_type=InventoryEventType.RECEIPT,
            quantity=Decimal("1000.0"),
            uom_code="L",
            source_ref="TX-ORIG-100",
        )
        orig_id = orig.id

    # 2. Reversal movement
    async with tenant_session(tenant_id) as session:
        rev = await service.reverse_movement(
            session=session,
            tenant_id=tenant_id,
            original_entry_id=orig_id,
            reason="Incorrect pump receipt entry",
        )
        assert rev.id != orig_id
        assert rev.reversal_of_id == orig_id
        assert rev.event_type == InventoryEventType.REVERSAL
        assert rev.original_quantity == Decimal("-1000.0000")
        assert rev.standardized_quantity == Decimal("-1000.0000")
        assert "REV-TX-ORIG-100" in rev.source_ref


@pytest.mark.asyncio
async def test_financial_journal_balanced_and_unbalanced(ledger_env):
    """Verifies double-entry journal balance requirement: debits must equal credits."""
    tenant_id = ledger_env["tenant_id"]
    service = FinancialLedgerService()

    # 1. Balanced journal: Debit 50,000 to Fuel Inventory, Credit 50,000 to Accounts Payable
    async with tenant_session(tenant_id) as session:
        journal = await service.post_journal(
            session=session,
            tenant_id=tenant_id,
            journal_number="JRN-2026-001",
            source_ref="PO-9901",
            lines=[
                {"account_code": "1200-INVENTORY", "entry_type": EntryType.DEBIT, "amount": Decimal("50000.00")},
                {"account_code": "2000-AP", "entry_type": EntryType.CREDIT, "amount": Decimal("50000.00")},
            ],
            description="Fuel stock delivery purchase",
        )
        assert journal.id is not None
        assert journal.status == JournalStatus.POSTED

    # 2. Unbalanced journal: Debit 50,000, Credit 45,000 -> must raise UnbalancedJournalError
    with pytest.raises(UnbalancedJournalError):
        async with tenant_session(tenant_id) as session:
            await service.post_journal(
                session=session,
                tenant_id=tenant_id,
                journal_number="JRN-2026-002",
                source_ref="PO-9902",
                lines=[
                    {"account_code": "1200-INVENTORY", "entry_type": EntryType.DEBIT, "amount": Decimal("50000.00")},
                    {"account_code": "2000-AP", "entry_type": EntryType.CREDIT, "amount": Decimal("45000.00")},
                ],
            )


@pytest.mark.asyncio
async def test_financial_journal_reversal_workflow(ledger_env):
    """Verifies financial journal reversal marks original as REVERSED and appends opposing balanced journal."""
    tenant_id = ledger_env["tenant_id"]
    service = FinancialLedgerService()

    orig_id = None
    async with tenant_session(tenant_id) as session:
        orig = await service.post_journal(
            session=session,
            tenant_id=tenant_id,
            journal_number="JRN-2026-010",
            source_ref="INV-771",
            lines=[
                {"account_code": "1100-BANK", "entry_type": EntryType.DEBIT, "amount": Decimal("25000.00")},
                {"account_code": "4000-REVENUE", "entry_type": EntryType.CREDIT, "amount": Decimal("25000.00")},
            ],
        )
        orig_id = orig.id

    async with tenant_session(tenant_id) as session:
        rev_journal = await service.reverse_journal(
            session=session,
            tenant_id=tenant_id,
            original_journal_id=orig_id,
            reversal_journal_number="JRN-2026-010-REV",
            reason="Customer payment voided",
        )
        assert rev_journal.reversal_of_id == orig_id
        assert rev_journal.status == JournalStatus.POSTED
        assert len(rev_journal.lines) == 2

        # Check opposing lines
        bank_rev = next(l for l in rev_journal.lines if l.account_code == "1100-BANK")
        rev_rev = next(l for l in rev_journal.lines if l.account_code == "4000-REVENUE")
        assert bank_rev.entry_type == EntryType.CREDIT
        assert rev_rev.entry_type == EntryType.DEBIT


@pytest.mark.asyncio
async def test_database_level_immutability_triggers(ledger_env):
    """Verifies that database triggers prevent UPDATE and DELETE on ledger and journal lines."""
    tenant_id = ledger_env["tenant_id"]
    inv_service = InventoryLedgerService()

    entry_id = None
    async with tenant_session(tenant_id) as session:
        entry = await inv_service.record_movement(
            session=session,
            tenant_id=tenant_id,
            node_id=ledger_env["source_node_id"],
            product_id=ledger_env["product_id"],
            event_type=InventoryEventType.RECEIPT,
            quantity=Decimal("100.0"),
            uom_code="L",
            source_ref="IMMUTABLE-TEST",
        )
        entry_id = entry.id

    # 1. Attempt UPDATE on inventory_ledger -> Must be blocked by DB
    with pytest.raises(Exception) as exc_update:
        async with tenant_session(tenant_id) as session:
            await session.execute(
                text("UPDATE inventory_ledger SET original_quantity = 999.0 WHERE id = :id"),
                {"id": entry_id},
            )
    assert "immutable" in str(exc_update.value).lower() or "permission denied" in str(exc_update.value).lower()

    # 2. Attempt DELETE on inventory_ledger -> Must be blocked by DB
    with pytest.raises(Exception) as exc_del:
        async with tenant_session(tenant_id) as session:
            await session.execute(
                text("DELETE FROM inventory_ledger WHERE id = :id"),
                {"id": entry_id},
            )
    assert "immutable" in str(exc_del.value).lower() or "permission denied" in str(exc_del.value).lower()


@pytest.mark.asyncio
async def test_multi_tenant_ledger_rls_isolation(ledger_env):
    """Verifies Row Level Security prevents cross-tenant access to ledger entries."""
    tenant1_id = ledger_env["tenant_id"]

    # Create Tenant 2
    tenant2_id = uuid.uuid4()
    async with tenant_session(tenant2_id) as s2_init:
        t2 = Tenant(id=tenant2_id, name="Other Dealer", slug=f"dealer-{tenant2_id.hex[:6]}", tenant_type=TenantType.DEALER)
        s2_init.add(t2)

    inv_service = InventoryLedgerService()
    entry1_id = None

    # Tenant 1 writes a movement
    async with tenant_session(tenant1_id) as s1:
        entry1 = await inv_service.record_movement(
            session=s1,
            tenant_id=tenant1_id,
            node_id=ledger_env["source_node_id"],
            product_id=ledger_env["product_id"],
            event_type=InventoryEventType.RECEIPT,
            quantity=Decimal("500.0"),
            uom_code="L",
            source_ref="T1-STOCK",
        )
        entry1_id = entry1.id

    # Tenant 2 queries inventory_ledger
    async with tenant_session(tenant2_id) as s2:
        res = await s2.execute(
            text("SELECT * FROM inventory_ledger WHERE id = :id"),
            {"id": entry1_id},
        )
        row = res.fetchone()
        assert row is None, "Tenant 2 must NOT be able to view Tenant 1 ledger entries!"
