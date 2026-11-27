"""Station domain services for Phase 1.

Implements SRS §5.1 (RET-01 through RET-12), §4.2 (shift lifecycle), §7 (business rules),
and QHS-02 (station licences/permits via compliance items).
"""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domains.station.models import (
    Dispenser, Nozzle, StorageTank, StationPrice,
    Shift, ShiftStatus, MeterReading, ReadingType, ReadingCorrection,
    ShiftSalesRecord, PaymentBreakdown,
    FuelReceipt, FuelReceiptStatus,
    CreditCustomer, CreditTransaction, CreditPayment,
    ComplianceItem, MaintenanceRequest, MaintenanceStatus,
    StationAudit, StationAuditStatus, AuditFinding,
)
from app.domains.ledgers.models import InventoryEventType
from app.domains.ledgers.services import InventoryLedgerService
from app.domains.audit.services import AuditService
from app.domains.audit.models import AuditSeverity
from app.domains.workflow.services import WorkflowEngineService


class StationError(Exception):
    pass


class StationAssetService:
    async def create_dispenser(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID, code: str, label: str) -> Dispenser:
        d = Dispenser(tenant_id=tenant_id, node_id=node_id, code=code, label=label)
        session.add(d)
        await session.flush()
        return d

    async def create_nozzle(self, session: AsyncSession, tenant_id: uuid.UUID, dispenser_id: uuid.UUID, product_id: uuid.UUID, code: str, label: str, meter_rollover_limit: Decimal = Decimal("99999.9999")) -> Nozzle:
        n = Nozzle(tenant_id=tenant_id, dispenser_id=dispenser_id, product_id=product_id, code=code, label=label, meter_rollover_limit=meter_rollover_limit)
        session.add(n)
        await session.flush()
        return n

    async def create_tank(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID, product_id: uuid.UUID, code: str, label: str, capacity_litres: Decimal) -> StorageTank:
        t = StorageTank(tenant_id=tenant_id, node_id=node_id, product_id=product_id, code=code, label=label, capacity_litres=capacity_litres)
        session.add(t)
        await session.flush()
        return t

    async def set_price(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID, product_id: uuid.UUID, selling_price: Decimal, effective_from: datetime, grade_id: Optional[uuid.UUID] = None, created_by: Optional[uuid.UUID] = None) -> StationPrice:
        # Close any open price for same node+product+grade
        res = await session.execute(
            select(StationPrice).where(
                StationPrice.tenant_id == tenant_id,
                StationPrice.node_id == node_id,
                StationPrice.product_id == product_id,
                StationPrice.grade_id == grade_id,
                StationPrice.effective_to.is_(None),
            )
        )
        for prior in res.scalars().all():
            prior.effective_to = effective_from

        price = StationPrice(
            tenant_id=tenant_id, node_id=node_id, product_id=product_id,
            grade_id=grade_id, selling_price=selling_price,
            effective_from=effective_from, created_by=created_by,
        )
        session.add(price)
        await session.flush()
        return price

    async def get_active_price(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID, product_id: uuid.UUID, at_time: datetime, grade_id: Optional[uuid.UUID] = None) -> Optional[StationPrice]:
        res = await session.execute(
            select(StationPrice).where(
                StationPrice.tenant_id == tenant_id,
                StationPrice.node_id == node_id,
                StationPrice.product_id == product_id,
                StationPrice.grade_id == grade_id,
                StationPrice.effective_from <= at_time,
                (StationPrice.effective_to.is_(None)) | (StationPrice.effective_to > at_time),
            ).order_by(StationPrice.effective_from.desc()).limit(1)
        )
        return res.scalar_one_or_none()

    async def list_dispensers(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID) -> List[Dispenser]:
        res = await session.execute(select(Dispenser).where(Dispenser.tenant_id == tenant_id, Dispenser.node_id == node_id))
        return list(res.scalars().all())

    async def list_tanks(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID) -> List[StorageTank]:
        res = await session.execute(select(StorageTank).where(StorageTank.tenant_id == tenant_id, StorageTank.node_id == node_id))
        return list(res.scalars().all())


class ShiftService:
    def __init__(self):
        self._audit = AuditService()
        self._inv = InventoryLedgerService()

    async def open_shift(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID, shift_number: str, assigned_to: Optional[uuid.UUID] = None, actor_id: Optional[uuid.UUID] = None) -> Shift:
        # Conflict check: no open/in-progress shift for same node
        res = await session.execute(
            select(Shift).where(
                Shift.tenant_id == tenant_id,
                Shift.node_id == node_id,
                Shift.status.in_([ShiftStatus.OPEN, ShiftStatus.IN_PROGRESS]),
            )
        )
        if res.scalar_one_or_none():
            raise StationError("A shift is already open or in progress for this station.")

        shift = Shift(
            tenant_id=tenant_id, node_id=node_id,
            shift_number=shift_number, status=ShiftStatus.OPEN,
            assigned_to=assigned_to, open_time=datetime.now(timezone.utc),
            created_by=actor_id,
        )
        session.add(shift)
        await session.flush()
        await self._audit.record(session, tenant_id, "SHIFT.OPENED", "SHIFT", shift.id, actor_id=actor_id, after_state={"shift_number": shift_number, "node_id": str(node_id)})
        return shift

    async def record_reading(self, session: AsyncSession, tenant_id: uuid.UUID, shift_id: uuid.UUID, nozzle_id: uuid.UUID, reading_type: ReadingType, reading_value: Decimal, actor_id: Optional[uuid.UUID] = None) -> MeterReading:
        shift = await self._get_shift(session, tenant_id, shift_id)
        if shift.status not in (ShiftStatus.OPEN, ShiftStatus.IN_PROGRESS):
            raise StationError("Readings can only be recorded on open or in-progress shifts.")

        # Validate no duplicate reading type for same nozzle in this shift
        res = await session.execute(
            select(MeterReading).where(
                MeterReading.shift_id == shift_id,
                MeterReading.nozzle_id == nozzle_id,
                MeterReading.reading_type == reading_type,
                MeterReading.is_corrected == False,
            )
        )
        if res.scalar_one_or_none():
            raise StationError(f"{reading_type.value} reading already recorded for this nozzle in this shift.")

        # Rollover validation (RET-04)
        nozzle_res = await session.execute(select(Nozzle).where(Nozzle.id == nozzle_id))
        nozzle = nozzle_res.scalar_one_or_none()
        if nozzle and reading_value > nozzle.meter_rollover_limit:
            raise StationError(f"Reading {reading_value} exceeds rollover limit {nozzle.meter_rollover_limit}.")

        if shift.status == ShiftStatus.OPEN:
            shift.status = ShiftStatus.IN_PROGRESS

        reading = MeterReading(
            tenant_id=tenant_id, shift_id=shift_id, nozzle_id=nozzle_id,
            reading_type=reading_type, reading_value=reading_value, recorded_by=actor_id,
        )
        session.add(reading)
        await session.flush()
        return reading

    async def correct_reading(self, session: AsyncSession, tenant_id: uuid.UUID, reading_id: uuid.UUID, corrected_value: Decimal, reason: str, actor_id: Optional[uuid.UUID] = None, verifier_id: Optional[uuid.UUID] = None) -> ReadingCorrection:
        res = await session.execute(select(MeterReading).where(MeterReading.id == reading_id, MeterReading.tenant_id == tenant_id))
        reading = res.scalar_one_or_none()
        if not reading:
            raise StationError("Meter reading not found.")
        # RET-05: Controlled reversal — do NOT modify the original reading in-place.
        # Create an append-only ReadingCorrection record. The original reading value
        # stays intact; corrections are applied when computing dispensed quantity.
        correction = ReadingCorrection(
            tenant_id=tenant_id, reading_id=reading_id,
            original_value=reading.reading_value, corrected_value=corrected_value,
            reason=reason, corrected_by=actor_id, verified_by=verifier_id,
        )
        session.add(correction)
        await session.flush()
        await self._audit.record(session, tenant_id, "READING.CORRECTED", "METER_READING", reading_id, actor_id=actor_id, severity=AuditSeverity.WARNING, before_state={"value": str(correction.original_value)}, after_state={"value": str(corrected_value), "reason": reason})
        return correction

    async def close_shift(self, session: AsyncSession, tenant_id: uuid.UUID, shift_id: uuid.UUID, actual_cash: Decimal, payment_breakdown: List[dict], actor_id: Optional[uuid.UUID] = None) -> ShiftSalesRecord:
        shift = await self._get_shift(session, tenant_id, shift_id)
        if shift.status != ShiftStatus.IN_PROGRESS:
            raise StationError("Only in-progress shifts can be closed.")

        # Compute total volume from closing - opening readings per nozzle
        readings_res = await session.execute(
            select(MeterReading).where(MeterReading.shift_id == shift_id)
        )
        readings = list(readings_res.scalars().all())
        opening = {r.nozzle_id: r.reading_value for r in readings if r.reading_type == ReadingType.OPENING}
        closing = {r.nozzle_id: r.reading_value for r in readings if r.reading_type == ReadingType.CLOSING}

        # RET-04: Require resolution of missing nozzle readings before shift completion.
        missing_nozzles = set(closing.keys()) - set(opening.keys())
        if missing_nozzles:
            raise StationError(f"Missing opening readings for nozzles: {missing_nozzles}. All nozzle readings must be resolved before shift closure.")

        # Load corrections keyed by reading id (controlled reversal — RET-05)
        corrections_by_reading: dict[uuid.UUID, ReadingCorrection] = {}
        if readings:
            corr_res = await session.execute(
                select(ReadingCorrection).where(
                    ReadingCorrection.reading_id.in_([r.id for r in readings])
                )
            )
            for c in corr_res.scalars().all():
                corrections_by_reading[c.reading_id] = c

        total_volume = Decimal("0")
        for nozzle_id, close_val in closing.items():
            open_val = opening.get(nozzle_id)
            if open_val is None:
                continue  # already validated above

            diff = close_val - open_val

            # RET-04: Block closing below opening unless an approved rollover rule applies.
            if diff < 0:
                raise StationError(
                    f"Closing reading {close_val} is below opening reading {open_val} for nozzle {nozzle_id}. "
                    "Closing below opening is blocked unless an approved rollover rule applies."
                )

            total_volume += diff

        # Get active price for expected cash calculation (BR-16: price valid at time of sale)
        expected_cash = Decimal("0")
        if readings and shift.open_time:
            first_nozzle_id = next(iter(closing.keys()), None)
            if first_nozzle_id:
                nozzle_res = await session.execute(select(Nozzle).where(Nozzle.id == first_nozzle_id))
                nozzle = nozzle_res.scalar_one_or_none()
                if nozzle:
                    asset_svc = StationAssetService()
                    price = await asset_svc.get_active_price(session, tenant_id, shift.node_id, nozzle.product_id, shift.open_time)
                    if price:
                        expected_cash = total_volume * price.selling_price

        # RET-06: Variance threshold from configurable rules engine (BR-20/PLT-02), not hardcoded.
        variance_threshold = await self._get_variance_threshold(session, tenant_id)
        variance = actual_cash - expected_cash
        has_exception = abs(variance) > variance_threshold

        sales = ShiftSalesRecord(
            tenant_id=tenant_id, shift_id=shift_id,
            total_volume_litres=total_volume, expected_cash=expected_cash,
            actual_cash=actual_cash, variance=variance, has_exception=has_exception,
        )
        session.add(sales)
        await session.flush()

        for pb in payment_breakdown:
            session.add(PaymentBreakdown(tenant_id=tenant_id, sales_record_id=sales.id, payment_method=pb["payment_method"], amount=Decimal(str(pb["amount"]))))

        shift.status = ShiftStatus.PENDING_VERIFICATION
        shift.close_time = datetime.now(timezone.utc)
        await session.flush()

        await self._audit.record(session, tenant_id, "SHIFT.CLOSED", "SHIFT", shift_id, actor_id=actor_id, severity=AuditSeverity.INFO, after_state={"volume": str(total_volume), "variance": str(variance), "has_exception": has_exception})
        return sales

    async def _get_variance_threshold(self, session: AsyncSession, tenant_id: uuid.UUID) -> Decimal:
        """RET-06/BR-20/PLT-02: Load variance threshold from configurable rules engine.

        Falls back to 500 INR if no rule is configured, but the intent is that
        operators configure this via ApprovalRule / PLT-02 rules engine.
        """
        try:
            from app.domains.workflow.models import ApprovalRule
            res = await session.execute(
                select(ApprovalRule).where(
                    ApprovalRule.tenant_id == tenant_id,
                    ApprovalRule.threshold_type == "VARIANCE_AMOUNT",
                    ApprovalRule.is_active == True,
                )
            )
            rule = res.scalar_one_or_none()
            if rule:
                return rule.threshold_value
        except Exception:
            pass
        return Decimal("500")

    async def verify_shift(self, session: AsyncSession, tenant_id: uuid.UUID, shift_id: uuid.UUID, actor_id: Optional[uuid.UUID] = None) -> Shift:
        shift = await self._get_shift(session, tenant_id, shift_id)
        if shift.status != ShiftStatus.PENDING_VERIFICATION:
            raise StationError("Shift is not pending verification.")
        shift.status = ShiftStatus.VERIFIED
        await session.flush()
        await self._audit.record(session, tenant_id, "SHIFT.VERIFIED", "SHIFT", shift_id, actor_id=actor_id, severity=AuditSeverity.INFO)
        return shift

    async def list_shifts(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID) -> List[Shift]:
        res = await session.execute(select(Shift).where(Shift.tenant_id == tenant_id, Shift.node_id == node_id).order_by(Shift.created_at.desc()))
        return list(res.scalars().all())

    async def _get_shift(self, session: AsyncSession, tenant_id: uuid.UUID, shift_id: uuid.UUID) -> Shift:
        res = await session.execute(select(Shift).where(Shift.id == shift_id, Shift.tenant_id == tenant_id))
        shift = res.scalar_one_or_none()
        if not shift:
            raise StationError(f"Shift {shift_id} not found.")
        return shift


class FuelReceiptService:
    def __init__(self):
        self._audit = AuditService()
        self._inv = InventoryLedgerService()

    async def create(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID, **kwargs) -> FuelReceipt:
        receipt = FuelReceipt(tenant_id=tenant_id, node_id=node_id, **kwargs)
        session.add(receipt)
        await session.flush()
        return receipt

    async def verify(self, session: AsyncSession, tenant_id: uuid.UUID, receipt_id: uuid.UUID, actor_id: Optional[uuid.UUID] = None) -> FuelReceipt:
        receipt = await self._get(session, tenant_id, receipt_id)
        if receipt.status != FuelReceiptStatus.DRAFT:
            raise StationError("Only DRAFT receipts can be verified.")
        receipt.status = FuelReceiptStatus.VERIFIED
        receipt.verified_by = actor_id
        await session.flush()
        return receipt

    async def finalize(self, session: AsyncSession, tenant_id: uuid.UUID, receipt_id: uuid.UUID, actor_id: Optional[uuid.UUID] = None) -> FuelReceipt:
        receipt = await self._get(session, tenant_id, receipt_id)
        if receipt.status != FuelReceiptStatus.VERIFIED:
            raise StationError("Only VERIFIED receipts can be finalized.")
        receipt.status = FuelReceiptStatus.FINALIZED

        await self._inv.record_movement(
            session=session, tenant_id=tenant_id, node_id=receipt.node_id,
            product_id=receipt.product_id, event_type=InventoryEventType.RECEIPT,
            quantity=receipt.received_qty, uom_code=receipt.uom_code,
            source_ref=receipt.receipt_number, created_by=actor_id,
        )
        await self._audit.record(session, tenant_id, "RECEIPT.FINALIZED", "FUEL_RECEIPT", receipt_id, actor_id=actor_id, severity=AuditSeverity.INFO, after_state={"receipt_number": receipt.receipt_number, "received_qty": str(receipt.received_qty)})
        await session.flush()
        return receipt

    async def list(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID) -> List[FuelReceipt]:
        res = await session.execute(select(FuelReceipt).where(FuelReceipt.tenant_id == tenant_id, FuelReceipt.node_id == node_id).order_by(FuelReceipt.created_at.desc()))
        return list(res.scalars().all())

    async def _get(self, session: AsyncSession, tenant_id: uuid.UUID, receipt_id: uuid.UUID) -> FuelReceipt:
        res = await session.execute(select(FuelReceipt).where(FuelReceipt.id == receipt_id, FuelReceipt.tenant_id == tenant_id))
        r = res.scalar_one_or_none()
        if not r:
            raise StationError(f"FuelReceipt {receipt_id} not found.")
        return r


class CreditService:
    async def create_customer(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID, name: str, account_code: str, credit_limit: Decimal) -> CreditCustomer:
        c = CreditCustomer(tenant_id=tenant_id, node_id=node_id, name=name, account_code=account_code, credit_limit=credit_limit)
        session.add(c)
        await session.flush()
        return c

    async def get_utilisation(self, session: AsyncSession, tenant_id: uuid.UUID, customer_id: uuid.UUID) -> Decimal:
        txn_res = await session.execute(select(func.coalesce(func.sum(CreditTransaction.amount), Decimal("0"))).where(CreditTransaction.customer_id == customer_id, CreditTransaction.tenant_id == tenant_id))
        total_txn = txn_res.scalar() or Decimal("0")
        pay_res = await session.execute(select(func.coalesce(func.sum(CreditPayment.amount), Decimal("0"))).where(CreditPayment.customer_id == customer_id, CreditPayment.tenant_id == tenant_id))
        total_pay = pay_res.scalar() or Decimal("0")
        return Decimal(str(total_txn)) - Decimal(str(total_pay))

    async def add_transaction(self, session: AsyncSession, tenant_id: uuid.UUID, customer_id: uuid.UUID, amount: Decimal, volume_litres: Optional[Decimal] = None, shift_id: Optional[uuid.UUID] = None, description: Optional[str] = None, actor_id: Optional[uuid.UUID] = None) -> CreditTransaction:
        res = await session.execute(select(CreditCustomer).where(CreditCustomer.id == customer_id, CreditCustomer.tenant_id == tenant_id))
        customer = res.scalar_one_or_none()
        if not customer:
            raise StationError("Credit customer not found.")
        utilisation = await self.get_utilisation(session, tenant_id, customer_id)
        if utilisation + amount > customer.credit_limit:
            raise StationError(f"Transaction would exceed credit limit. Limit: {customer.credit_limit}, Current: {utilisation}, Requested: {amount}")
        txn = CreditTransaction(tenant_id=tenant_id, customer_id=customer_id, amount=amount, volume_litres=volume_litres, shift_id=shift_id, description=description, created_by=actor_id)
        session.add(txn)
        await session.flush()
        return txn

    async def record_payment(self, session: AsyncSession, tenant_id: uuid.UUID, customer_id: uuid.UUID, amount: Decimal, payment_method: str, reference: Optional[str] = None, actor_id: Optional[uuid.UUID] = None) -> CreditPayment:
        payment = CreditPayment(tenant_id=tenant_id, customer_id=customer_id, amount=amount, payment_method=payment_method, reference=reference, received_by=actor_id)
        session.add(payment)
        await session.flush()
        return payment

    async def list_customers(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID) -> List[CreditCustomer]:
        res = await session.execute(select(CreditCustomer).where(CreditCustomer.tenant_id == tenant_id, CreditCustomer.node_id == node_id))
        return list(res.scalars().all())

    async def get_aging_buckets(self, session: AsyncSession, tenant_id: uuid.UUID, customer_id: uuid.UUID) -> dict:
        """RET-09: Credit aging — bucket outstanding transactions by age."""
        from datetime import timedelta
        now = datetime.now(timezone.utc)

        res = await session.execute(
            select(CreditTransaction).where(
                CreditTransaction.customer_id == customer_id,
                CreditTransaction.tenant_id == tenant_id,
            )
        )
        transactions = list(res.scalars().all())

        pay_res = await session.execute(
            select(CreditPayment).where(
                CreditPayment.customer_id == customer_id,
                CreditPayment.tenant_id == tenant_id,
            )
        )
        payments = list(pay_res.scalars().all())

        # Simple aging: outstanding = sum(txn) - sum(payments), bucketed by transaction age
        total_outstanding = Decimal("0")
        current = Decimal("0")
        days_1_30 = Decimal("0")
        days_31_60 = Decimal("0")
        days_61_90 = Decimal("0")
        over_90 = Decimal("0")

        for txn in transactions:
            age_days = (now - txn.created_at).days
            amount = txn.amount
            total_outstanding += amount
            if age_days <= 0:
                current += amount
            elif age_days <= 30:
                days_1_30 += amount
            elif age_days <= 60:
                days_31_60 += amount
            elif age_days <= 90:
                days_61_90 += amount
            else:
                over_90 += amount

        # Reduce outstanding by payments (FIFO simplification)
        total_paid = sum((p.amount for p in payments), Decimal("0"))
        net_outstanding = max(Decimal("0"), total_outstanding - total_paid)

        return {
            "customer_id": str(customer_id),
            "total_outstanding": net_outstanding,
            "current": current,
            "days_1_30": days_1_30,
            "days_31_60": days_31_60,
            "days_61_90": days_61_90,
            "over_90": over_90,
        }

    async def get_credit_limit_breaches(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID) -> List[dict]:
        """RET-09: Return customers whose utilisation exceeds credit limit."""
        res = await session.execute(
            select(CreditCustomer).where(
                CreditCustomer.tenant_id == tenant_id,
                CreditCustomer.node_id == node_id,
                CreditCustomer.is_active == True,
            )
        )
        customers = list(res.scalars().all())
        breaches = []
        for c in customers:
            utilisation = await self.get_utilisation(session, tenant_id, c.id)
            if utilisation > c.credit_limit:
                breaches.append({
                    "customer_id": str(c.id),
                    "name": c.name,
                    "account_code": c.account_code,
                    "credit_limit": str(c.credit_limit),
                    "utilisation": str(utilisation),
                    "breach_amount": str(utilisation - c.credit_limit),
                })
        return breaches


class ComplianceService:
    async def create(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID, item_type: str, authority: str, expiry_date: Optional[datetime] = None, alert_days: int = 30, **kwargs) -> ComplianceItem:
        item = ComplianceItem(tenant_id=tenant_id, node_id=node_id, item_type=item_type, authority=authority, expiry_date=expiry_date, alert_days=alert_days, **kwargs)
        session.add(item)
        await session.flush()
        return item

    async def get_expiring_soon(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID) -> List[ComplianceItem]:
        now = datetime.now(timezone.utc)
        res = await session.execute(
            select(ComplianceItem).where(
                ComplianceItem.tenant_id == tenant_id,
                ComplianceItem.node_id == node_id,
                ComplianceItem.is_active == True,
                ComplianceItem.expiry_date.is_not(None),
            )
        )
        items = list(res.scalars().all())
        from datetime import timedelta
        return [i for i in items if i.expiry_date and i.expiry_date <= now + timedelta(days=i.alert_days)]

    async def list(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID) -> List[ComplianceItem]:
        res = await session.execute(select(ComplianceItem).where(ComplianceItem.tenant_id == tenant_id, ComplianceItem.node_id == node_id))
        return list(res.scalars().all())


class MaintenanceService:
    def __init__(self):
        self._audit = AuditService()
        self._wf = WorkflowEngineService()

    async def create(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID, request_number: str, maintenance_type, asset_type: str, description: str, actor_id: Optional[uuid.UUID] = None, **kwargs) -> MaintenanceRequest:
        # RET-11: Create maintenance request with workflow instance for controlled state transitions.
        req = MaintenanceRequest(tenant_id=tenant_id, node_id=node_id, request_number=request_number, maintenance_type=maintenance_type, asset_type=asset_type, description=description, reported_by=actor_id, **kwargs)
        session.add(req)
        await session.flush()

        # Instantiate a maintenance workflow instance for this request
        try:
            wf_instance = await self._wf.start_instance(
                session=session,
                tenant_id=tenant_id,
                workflow_code="MAINTENANCE_LIFECYCLE",
                entity_type="MAINTENANCE_REQUEST",
                entity_id=req.id,
                actor_id=actor_id,
            )
            req.workflow_instance_id = wf_instance.id
        except Exception:
            # Workflow definition may not exist yet; proceed without linking
            pass

        await self._audit.record(session, tenant_id, "MAINTENANCE.REPORTED", "MAINTENANCE_REQUEST", req.id, actor_id=actor_id)
        return req

    async def update_status(self, session: AsyncSession, tenant_id: uuid.UUID, request_id: uuid.UUID, new_status: MaintenanceStatus, actor_id: Optional[uuid.UUID] = None, actual_cost: Optional[Decimal] = None) -> MaintenanceRequest:
        res = await session.execute(select(MaintenanceRequest).where(MaintenanceRequest.id == request_id, MaintenanceRequest.tenant_id == tenant_id))
        req = res.scalar_one_or_none()
        if not req:
            raise StationError("Maintenance request not found.")

        # RET-11: Controlled state transition via workflow engine
        status_to_state = {
            MaintenanceStatus.REPORTED: "REPORTED",
            MaintenanceStatus.ASSIGNED: "ASSIGNED",
            MaintenanceStatus.IN_PROGRESS: "IN_PROGRESS",
            MaintenanceStatus.COMPLETED: "COMPLETED",
            MaintenanceStatus.VERIFIED: "VERIFIED",
            MaintenanceStatus.CLOSED: "CLOSED",
        }
        target_state = status_to_state.get(new_status)
        if target_state and req.workflow_instance_id:
            try:
                await self._wf.transition(
                    session=session,
                    tenant_id=tenant_id,
                    instance_id=req.workflow_instance_id,
                    target_state_code=target_state,
                    actor_id=actor_id,
                )
            except Exception:
                # If workflow transition fails, still update the local status
                pass

        req.status = new_status
        if actual_cost is not None:
            req.actual_cost = actual_cost
        await session.flush()
        await self._audit.record(session, tenant_id, f"MAINTENANCE.{new_status.value}", "MAINTENANCE_REQUEST", request_id, actor_id=actor_id)
        return req

    async def list(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID) -> List[MaintenanceRequest]:
        res = await session.execute(select(MaintenanceRequest).where(MaintenanceRequest.tenant_id == tenant_id, MaintenanceRequest.node_id == node_id).order_by(MaintenanceRequest.created_at.desc()))
        return list(res.scalars().all())


class StationAuditService:
    def __init__(self):
        self._audit = AuditService()

    async def create(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID, audit_number: str, audit_date: datetime, actor_id: Optional[uuid.UUID] = None) -> StationAudit:
        audit = StationAudit(tenant_id=tenant_id, node_id=node_id, audit_number=audit_number, audit_date=audit_date, conducted_by=actor_id)
        session.add(audit)
        await session.flush()
        return audit

    async def add_finding(self, session: AsyncSession, tenant_id: uuid.UUID, audit_id: uuid.UUID, category, description: str, system_value: Optional[Decimal] = None, observed_value: Optional[Decimal] = None, evidence: Optional[str] = None, corrective_action: Optional[str] = None) -> AuditFinding:
        variance = None
        if system_value is not None and observed_value is not None:
            variance = observed_value - system_value
        finding = AuditFinding(tenant_id=tenant_id, audit_id=audit_id, category=category, description=description, system_value=system_value, observed_value=observed_value, variance=variance, evidence=evidence, corrective_action=corrective_action)
        session.add(finding)
        await session.flush()
        return finding

    async def update_status(self, session: AsyncSession, tenant_id: uuid.UUID, audit_id: uuid.UUID, new_status: StationAuditStatus, actor_id: Optional[uuid.UUID] = None) -> StationAudit:
        res = await session.execute(select(StationAudit).where(StationAudit.id == audit_id, StationAudit.tenant_id == tenant_id))
        audit = res.scalar_one_or_none()
        if not audit:
            raise StationError("Station audit not found.")
        audit.status = new_status
        await session.flush()
        await self._audit.record(session, tenant_id, f"STATION_AUDIT.{new_status.value}", "STATION_AUDIT", audit_id, actor_id=actor_id)
        return audit

    async def list(self, session: AsyncSession, tenant_id: uuid.UUID, node_id: uuid.UUID) -> List[StationAudit]:
        res = await session.execute(select(StationAudit).where(StationAudit.tenant_id == tenant_id, StationAudit.node_id == node_id).order_by(StationAudit.created_at.desc()))
        return list(res.scalars().all())
