"""Domain services for quantity ledgers, custody transfers, and financial double-entry journals.

Implements SRS §2.4, §7 (BR-01, BR-02, BR-06, BR-11, BR-12, BR-18), §8, and §14.
"""

from decimal import Decimal
import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domains.ledgers.models import (
    CustodyTransfer,
    EntryType,
    FinancialJournal,
    FinancialJournalLine,
    InventoryEventType,
    InventoryLedger,
    JournalStatus,
)
from app.domains.master_data.uom_service import UoMConversionEngine


class UnbalancedJournalError(Exception):
    """Raised when a financial journal does not have equal debit and credit sums."""
    pass


class LedgerError(Exception):
    """Generic ledger domain error."""
    pass


class InventoryLedgerService:
    """Service handling append-only physical inventory movements and custody transfers."""

    def __init__(self, uom_engine: Optional[UoMConversionEngine] = None):
        self.uom_engine = uom_engine or UoMConversionEngine()

    async def record_movement(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        node_id: uuid.UUID,
        product_id: uuid.UUID,
        event_type: InventoryEventType,
        quantity: Decimal,
        uom_code: str,
        source_ref: str,
        batch_id: Optional[str] = None,
        reason: Optional[str] = None,
        created_by: Optional[uuid.UUID] = None,
        reference_density_kg_per_l: Optional[Decimal] = None,
    ) -> InventoryLedger:
        """Records an append-only inventory ledger movement standardizing to base unit (BR-12)."""
        # Determine standard base unit for the UoM dimension
        dimension = self.uom_engine.get_dimension(uom_code)
        base_uom_code = "L" if dimension == "VOLUME" else "KG"

        conv_result = self.uom_engine.convert_quantity(
            quantity=quantity,
            from_uom=uom_code,
            to_uom=base_uom_code,
            reference_density_kg_per_l=reference_density_kg_per_l,
        )

        ledger_entry = InventoryLedger(
            tenant_id=tenant_id,
            node_id=node_id,
            product_id=product_id,
            batch_id=batch_id,
            event_type=event_type,
            original_quantity=quantity,
            original_uom=uom_code,
            standardized_quantity=conv_result.standardized_quantity,
            standardized_uom=conv_result.standardized_uom,
            conversion_factor=conv_result.conversion_factor_used,
            source_ref=source_ref,
            reason=reason,
            created_by=created_by,
        )
        session.add(ledger_entry)
        await session.flush()
        return ledger_entry

    async def reverse_movement(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        original_entry_id: uuid.UUID,
        reason: str,
        created_by: Optional[uuid.UUID] = None,
    ) -> InventoryLedger:
        """Appends a compensating reversal entry referencing the original movement (BR-02, BR-18)."""
        stmt = select(InventoryLedger).where(
            InventoryLedger.id == original_entry_id,
            InventoryLedger.tenant_id == tenant_id,
        )
        res = await session.execute(stmt)
        orig = res.scalar_one_or_none()
        if not orig:
            raise LedgerError(f"Inventory ledger entry {original_entry_id} not found")

        reversal_entry = InventoryLedger(
            tenant_id=tenant_id,
            node_id=orig.node_id,
            product_id=orig.product_id,
            batch_id=orig.batch_id,
            event_type=InventoryEventType.REVERSAL,
            original_quantity=-orig.original_quantity,
            original_uom=orig.original_uom,
            standardized_quantity=-orig.standardized_quantity,
            standardized_uom=orig.standardized_uom,
            conversion_factor=orig.conversion_factor,
            reversal_of_id=orig.id,
            source_ref=f"REV-{orig.source_ref}",
            reason=reason,
            created_by=created_by,
        )
        session.add(reversal_entry)
        await session.flush()
        return reversal_entry

    async def record_custody_transfer(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        source_node_id: uuid.UUID,
        destination_node_id: uuid.UUID,
        product_id: uuid.UUID,
        quantity: Decimal,
        uom_code: str,
        quality_spec_ref: Optional[str] = None,
        reference_density_kg_per_l: Optional[Decimal] = None,
    ) -> CustodyTransfer:
        """Records a custody transfer between physical nodes (BR-11)."""
        dimension = self.uom_engine.get_dimension(uom_code)
        base_uom_code = "L" if dimension == "VOLUME" else "KG"

        conv_result = self.uom_engine.convert_quantity(
            quantity=quantity,
            from_uom=uom_code,
            to_uom=base_uom_code,
            reference_density_kg_per_l=reference_density_kg_per_l,
        )

        transfer = CustodyTransfer(
            tenant_id=tenant_id,
            source_node_id=source_node_id,
            destination_node_id=destination_node_id,
            product_id=product_id,
            original_quantity=quantity,
            original_uom=uom_code,
            standardized_quantity=conv_result.standardized_quantity,
            standardized_uom=conv_result.standardized_uom,
            quality_spec_ref=quality_spec_ref,
        )
        session.add(transfer)
        await session.flush()
        return transfer


class FinancialLedgerService:
    """Service handling double-entry financial journals and immutable postings."""

    async def post_journal(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        journal_number: str,
        source_ref: str,
        lines: List[Dict[str, Any]],
        posting_date: Optional[date] = None,
        description: Optional[str] = None,
        created_by: Optional[uuid.UUID] = None,
    ) -> FinancialJournal:
        """Posts a balanced double-entry financial journal. Raises UnbalancedJournalError if unbalanced."""
        if len(lines) < 2:
            raise UnbalancedJournalError("A financial journal entry must contain at least two lines.")

        total_debit = Decimal("0.0000")
        total_credit = Decimal("0.0000")

        journal = FinancialJournal(
            tenant_id=tenant_id,
            journal_number=journal_number,
            posting_date=posting_date or date.today(),
            status=JournalStatus.POSTED,
            source_ref=source_ref,
            description=description,
            created_by=created_by,
        )
        session.add(journal)
        await session.flush()

        for line_data in lines:
            entry_type = line_data["entry_type"]
            if isinstance(entry_type, str):
                entry_type = EntryType(entry_type)

            amount = Decimal(str(line_data["amount"]))
            if amount <= Decimal("0.0000"):
                raise LedgerError("Line amounts must be strictly positive.")

            if entry_type == EntryType.DEBIT:
                total_debit += amount
            elif entry_type == EntryType.CREDIT:
                total_credit += amount

            line = FinancialJournalLine(
                journal_id=journal.id,
                tenant_id=tenant_id,
                account_code=line_data["account_code"],
                party_id=line_data.get("party_id"),
                entry_type=entry_type,
                amount=amount,
                currency=line_data.get("currency", "INR"),
                description=line_data.get("description"),
            )
            session.add(line)

        if total_debit != total_credit:
            raise UnbalancedJournalError(
                f"Debits must equal credits. Total debit: {total_debit}, Total credit: {total_credit}"
            )

        await session.flush()
        return journal

    async def reverse_journal(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        original_journal_id: uuid.UUID,
        reversal_journal_number: str,
        reason: str,
        created_by: Optional[uuid.UUID] = None,
    ) -> FinancialJournal:
        """Reverses a posted journal by appending an opposite balanced journal and updating status to REVERSED."""
        stmt = (
            select(FinancialJournal)
            .options(selectinload(FinancialJournal.lines))
            .where(
                FinancialJournal.id == original_journal_id,
                FinancialJournal.tenant_id == tenant_id,
            )
        )
        res = await session.execute(stmt)
        orig = res.scalar_one_or_none()
        if not orig:
            raise LedgerError(f"Financial journal {original_journal_id} not found")

        if orig.status == JournalStatus.REVERSED:
            raise LedgerError(f"Journal {orig.journal_number} has already been reversed")

        # Mark original as REVERSED
        orig.status = JournalStatus.REVERSED

        reversal_lines = []
        for line in orig.lines:
            opposing_entry_type = EntryType.CREDIT if line.entry_type == EntryType.DEBIT else EntryType.DEBIT
            reversal_lines.append(
                FinancialJournalLine(
                    tenant_id=tenant_id,
                    account_code=line.account_code,
                    party_id=line.party_id,
                    entry_type=opposing_entry_type,
                    amount=line.amount,
                    currency=line.currency,
                    description=f"Reversal line for {line.account_code}: {line.description or ''}".strip(),
                )
            )

        # Create reversal journal with lines
        reversal_journal = FinancialJournal(
            tenant_id=tenant_id,
            journal_number=reversal_journal_number,
            posting_date=date.today(),
            status=JournalStatus.POSTED,
            source_ref=f"REV-{orig.source_ref}",
            reversal_of_id=orig.id,
            description=f"Reversal of {orig.journal_number}: {reason}",
            created_by=created_by,
            lines=reversal_lines,
        )
        session.add(reversal_journal)
        await session.flush()
        return reversal_journal
