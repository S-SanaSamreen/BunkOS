"""Commercial finance, party ledger and invoicing services (FIN)."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import List, Optional
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.fin.models import (
    CommercialInvoice,
    CommercialInvoiceItem,
    CommercialPayment,
    InvoiceStatus,
    PartyEntryType,
    PartyLedgerEntry,
    PaymentMethod,
)
from app.domains.ind.models import IndentHeader, IndentItem


class FinanceError(Exception):
    """Domain error in Finance operations."""
    pass


class FinanceService:
    async def get_running_balance(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        partner_id: uuid.UUID,
    ) -> Decimal:
        """Calculate net outstanding balance for a trading partner."""
        query = (
            select(
                func.coalesce(func.sum(PartyLedgerEntry.debit_amount), Decimal("0.0000"))
                - func.coalesce(func.sum(PartyLedgerEntry.credit_amount), Decimal("0.0000"))
            )
            .where(
                PartyLedgerEntry.tenant_id == tenant_id,
                PartyLedgerEntry.partner_id == partner_id,
            )
        )
        res = await session.execute(query)
        return res.scalar() or Decimal("0.0000")

    async def get_party_ledger(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        partner_id: uuid.UUID,
    ) -> List[PartyLedgerEntry]:
        """List all party ledger entries for a trading partner."""
        query = (
            select(PartyLedgerEntry)
            .where(
                PartyLedgerEntry.tenant_id == tenant_id,
                PartyLedgerEntry.partner_id == partner_id,
            )
            .order_by(PartyLedgerEntry.entry_date.desc(), PartyLedgerEntry.created_at.desc())
        )
        res = await session.execute(query)
        return list(res.scalars().all())

    async def list_invoices(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        partner_id: Optional[uuid.UUID] = None,
    ) -> List[CommercialInvoice]:
        """List commercial invoices with items."""
        from sqlalchemy.orm import selectinload
        query = (
            select(CommercialInvoice)
            .options(selectinload(CommercialInvoice.items))
            .where(CommercialInvoice.tenant_id == tenant_id)
        )
        if partner_id:
            query = query.where(CommercialInvoice.partner_id == partner_id)
        res = await session.execute(query.order_by(CommercialInvoice.invoice_date.desc()))
        return list(res.scalars().all())

    async def record_party_entry(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        partner_id: uuid.UUID,
        entry_date: date,
        entry_type: PartyEntryType,
        document_number: str,
        debit: Decimal = Decimal("0.0000"),
        credit: Decimal = Decimal("0.0000"),
        reference: Optional[str] = None,
    ) -> PartyLedgerEntry:
        """Append an immutable entry to the party ledger."""
        current_balance = await self.get_running_balance(session, tenant_id, partner_id)
        new_balance = current_balance + debit - credit

        entry = PartyLedgerEntry(
            tenant_id=tenant_id,
            partner_id=partner_id,
            entry_date=entry_date,
            entry_type=entry_type,
            document_number=document_number,
            debit_amount=debit,
            credit_amount=credit,
            running_balance=new_balance,
            reference=reference,
        )
        session.add(entry)
        await session.flush()
        return entry

    async def generate_invoice_from_indent(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        indent_id: uuid.UUID,
        partner_id: uuid.UUID,
        credit_days: int = 15,
    ) -> CommercialInvoice:
        """Generate commercial tax invoice from dispatched indent and post debit to party ledger."""
        query = select(IndentHeader).where(IndentHeader.tenant_id == tenant_id, IndentHeader.id == indent_id)
        indent = (await session.execute(query)).scalar_one_or_none()
        if not indent:
            raise FinanceError("Indent not found")

        items_query = select(IndentItem).where(IndentItem.tenant_id == tenant_id, IndentItem.indent_id == indent_id)
        items = list((await session.execute(items_query)).scalars().all())
        if not items:
            raise FinanceError("Cannot invoice an indent with zero items")

        inv_num = f"INV-{datetime.now(timezone.utc).strftime('%Y%m')}-{uuid.uuid4().hex[:6].upper()}"
        today = date.today()
        due = today + timedelta(days=credit_days)

        subtotal = sum(i.allocated_quantity_litres * i.unit_price for i in items)
        total_tax = sum(i.tax_amount for i in items)
        grand_total = subtotal + total_tax

        invoice = CommercialInvoice(
            tenant_id=tenant_id,
            invoice_number=inv_num,
            indent_id=indent_id,
            partner_id=partner_id,
            invoice_date=today,
            due_date=due,
            subtotal_amount=subtotal,
            tax_amount=total_tax,
            total_amount=grand_total,
            paid_amount=Decimal("0.0000"),
            status=InvoiceStatus.ISSUED,
        )
        session.add(invoice)
        await session.flush()

        for item in items:
            base_amt = item.allocated_quantity_litres * item.unit_price
            inv_item = CommercialInvoiceItem(
                tenant_id=tenant_id,
                invoice_id=invoice.id,
                product_id=item.product_id,
                quantity_litres=item.allocated_quantity_litres,
                unit_price=item.unit_price,
                base_amount=base_amt,
                tax_amount=item.tax_amount,
                total_amount=base_amt + item.tax_amount,
            )
            session.add(inv_item)

        await session.flush()

        # Post debit to party ledger
        await self.record_party_entry(
            session=session,
            tenant_id=tenant_id,
            partner_id=partner_id,
            entry_date=today,
            entry_type=PartyEntryType.INVOICE,
            document_number=inv_num,
            debit=grand_total,
            credit=Decimal("0.0000"),
            reference=f"Indent: {indent.indent_number}",
        )

        await session.refresh(invoice, ["items"])
        return invoice

    async def record_payment(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        partner_id: uuid.UUID,
        payment_method: PaymentMethod,
        amount: Decimal,
        reference_number: str,
        invoice_id: Optional[uuid.UUID] = None,
    ) -> CommercialPayment:
        """Record commercial settlement payment and credit party ledger."""
        pay_num = f"PAY-{datetime.now(timezone.utc).strftime('%Y%m')}-{uuid.uuid4().hex[:6].upper()}"
        today = date.today()

        payment = CommercialPayment(
            tenant_id=tenant_id,
            partner_id=partner_id,
            payment_number=pay_num,
            payment_date=today,
            payment_method=payment_method,
            amount=amount,
            reference_number=reference_number,
            unallocated_amount=amount,
        )
        session.add(payment)
        await session.flush()

        # Post credit to party ledger
        await self.record_party_entry(
            session=session,
            tenant_id=tenant_id,
            partner_id=partner_id,
            entry_date=today,
            entry_type=PartyEntryType.PAYMENT,
            document_number=pay_num,
            debit=Decimal("0.0000"),
            credit=amount,
            reference=f"Ref: {reference_number}",
        )

        # Allocate against specific invoice if provided
        if invoice_id:
            inv_query = select(CommercialInvoice).where(
                CommercialInvoice.tenant_id == tenant_id, CommercialInvoice.id == invoice_id
            )
            invoice = (await session.execute(inv_query)).scalar_one_or_none()
            if invoice:
                allocated = min(payment.unallocated_amount, invoice.total_amount - invoice.paid_amount)
                invoice.paid_amount += allocated
                payment.unallocated_amount -= allocated
                if invoice.paid_amount >= invoice.total_amount:
                    invoice.status = InvoiceStatus.PAID
                else:
                    invoice.status = InvoiceStatus.PARTIALLY_PAID

        await session.flush()
        return payment
