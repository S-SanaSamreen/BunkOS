"""Commercial Operations domain services (COM): B2B Fleet, Cards, Contracts, Authorizations & Ledger."""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.com.models import (
    AuthStatus,
    B2BAccount,
    B2BAccountStatus,
    B2BLedgerEntry,
    B2BLedgerEntryType,
    BulkSupplyContract,
    ContractStatus,
    FleetAssetStatus,
    FleetDispenseAuthorization,
    FleetVehicle,
    FuelCard,
)


class CommercialError(Exception):
    """Domain error in Commercial Operations."""
    pass


class CommercialService:
    async def create_b2b_account(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        account_code: str,
        company_name: str,
        credit_limit: Decimal,
        tax_id: Optional[str] = None,
        billing_cycle_days: int = 30,
    ) -> B2BAccount:
        acct = B2BAccount(
            tenant_id=tenant_id,
            account_code=account_code,
            company_name=company_name,
            tax_id=tax_id,
            credit_limit=credit_limit,
            current_balance=Decimal("0.0000"),
            billing_cycle_days=billing_cycle_days,
            status=B2BAccountStatus.ACTIVE,
        )
        session.add(acct)
        await session.flush()
        await session.refresh(acct)
        return acct

    async def list_b2b_accounts(self, session: AsyncSession, tenant_id: uuid.UUID) -> List[B2BAccount]:
        res = await session.execute(
            select(B2BAccount).where(B2BAccount.tenant_id == tenant_id).order_by(B2BAccount.company_name)
        )
        return list(res.scalars().all())

    async def register_vehicle(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        account_id: uuid.UUID,
        registration_number: str,
        vehicle_type: str = "TRUCK",
        allowed_product_codes: Optional[List[str]] = None,
        monthly_limit_litres: Decimal = Decimal("5000.0000"),
    ) -> FleetVehicle:
        vehicle = FleetVehicle(
            tenant_id=tenant_id,
            account_id=account_id,
            registration_number=registration_number.upper().strip(),
            vehicle_type=vehicle_type,
            allowed_product_codes=allowed_product_codes or ["HSD", "MS"],
            monthly_limit_litres=monthly_limit_litres,
            status=FleetAssetStatus.ACTIVE,
        )
        session.add(vehicle)
        await session.flush()
        await session.refresh(vehicle)
        return vehicle

    async def list_vehicles(
        self, session: AsyncSession, tenant_id: uuid.UUID, account_id: Optional[uuid.UUID] = None
    ) -> List[FleetVehicle]:
        query = select(FleetVehicle).where(FleetVehicle.tenant_id == tenant_id)
        if account_id:
            query = query.where(FleetVehicle.account_id == account_id)
        res = await session.execute(query.order_by(FleetVehicle.registration_number))
        return list(res.scalars().all())

    async def issue_fuel_card(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        account_id: uuid.UUID,
        card_number: str,
        vehicle_id: Optional[uuid.UUID] = None,
        daily_limit_amount: Decimal = Decimal("50000.0000"),
    ) -> FuelCard:
        card = FuelCard(
            tenant_id=tenant_id,
            account_id=account_id,
            vehicle_id=vehicle_id,
            card_number=card_number,
            daily_limit_amount=daily_limit_amount,
            status=FleetAssetStatus.ACTIVE,
        )
        session.add(card)
        await session.flush()
        await session.refresh(card)
        return card

    async def list_fuel_cards(
        self, session: AsyncSession, tenant_id: uuid.UUID, account_id: Optional[uuid.UUID] = None
    ) -> List[FuelCard]:
        query = select(FuelCard).where(FuelCard.tenant_id == tenant_id)
        if account_id:
            query = query.where(FuelCard.account_id == account_id)
        res = await session.execute(query.order_by(FuelCard.card_number))
        return list(res.scalars().all())

    async def set_card_status(
        self, session: AsyncSession, tenant_id: uuid.UUID, card_id: uuid.UUID, status: FleetAssetStatus
    ) -> FuelCard:
        res = await session.execute(
            select(FuelCard).where(FuelCard.tenant_id == tenant_id, FuelCard.id == card_id)
        )
        card = res.scalar_one_or_none()
        if not card:
            raise CommercialError("Fuel card not found")
        card.status = status
        await session.flush()
        await session.refresh(card)
        return card

    async def create_bulk_contract(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        account_id: uuid.UUID,
        product_id: uuid.UUID,
        contract_number: str,
        committed_volume_kl: Decimal,
        contracted_rate_per_litre: Decimal,
        valid_from: date,
        valid_to: Optional[date] = None,
    ) -> BulkSupplyContract:
        contract = BulkSupplyContract(
            tenant_id=tenant_id,
            account_id=account_id,
            product_id=product_id,
            contract_number=contract_number,
            committed_volume_kl=committed_volume_kl,
            contracted_rate_per_litre=contracted_rate_per_litre,
            valid_from=valid_from,
            valid_to=valid_to,
            status=ContractStatus.ACTIVE,
        )
        session.add(contract)
        await session.flush()
        await session.refresh(contract)
        return contract

    async def list_bulk_contracts(self, session: AsyncSession, tenant_id: uuid.UUID) -> List[BulkSupplyContract]:
        res = await session.execute(
            select(BulkSupplyContract).where(BulkSupplyContract.tenant_id == tenant_id).order_by(BulkSupplyContract.valid_from.desc())
        )
        return list(res.scalars().all())

    async def authorize_and_capture_dispense(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        account_id: uuid.UUID,
        node_id: uuid.UUID,
        product_id: uuid.UUID,
        quantity_litres: Decimal,
        unit_price: Decimal,
        vehicle_id: Optional[uuid.UUID] = None,
        card_id: Optional[uuid.UUID] = None,
    ) -> FleetDispenseAuthorization:
        """Validate B2B account credit, vehicle/card status, capture dispense, and post immutable B2B ledger debit."""
        acct_res = await session.execute(
            select(B2BAccount).where(B2BAccount.tenant_id == tenant_id, B2BAccount.id == account_id)
        )
        acct = acct_res.scalar_one_or_none()
        if not acct:
            raise CommercialError("B2B account not found")
        if acct.status != B2BAccountStatus.ACTIVE:
            raise CommercialError(f"B2B account {acct.account_code} is {acct.status.value}")

        if vehicle_id:
            v_res = await session.execute(
                select(FleetVehicle).where(FleetVehicle.tenant_id == tenant_id, FleetVehicle.id == vehicle_id)
            )
            vehicle = v_res.scalar_one_or_none()
            if not vehicle or vehicle.status != FleetAssetStatus.ACTIVE:
                raise CommercialError("Fleet vehicle is inactive or blocked")
            if quantity_litres > vehicle.monthly_limit_litres:
                raise CommercialError(f"Requested {quantity_litres}L exceeds vehicle limit {vehicle.monthly_limit_litres}L")

        if card_id:
            c_res = await session.execute(
                select(FuelCard).where(FuelCard.tenant_id == tenant_id, FuelCard.id == card_id)
            )
            card = c_res.scalar_one_or_none()
            if not card or card.status != FleetAssetStatus.ACTIVE:
                raise CommercialError("Fuel card is blocked or inactive")

        total_amount = (quantity_litres * unit_price).quantize(Decimal("0.0001"))
        if card_id and total_amount > card.daily_limit_amount:
            raise CommercialError(f"Transaction ₹{total_amount} exceeds card daily limit ₹{card.daily_limit_amount}")

        if acct.current_balance + total_amount > acct.credit_limit:
            raise CommercialError(
                f"Authorization declined: projected balance ₹{acct.current_balance + total_amount} exceeds credit limit ₹{acct.credit_limit}"
            )

        auth_code = f"AUTH-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        auth = FleetDispenseAuthorization(
            tenant_id=tenant_id,
            auth_code=auth_code,
            account_id=account_id,
            vehicle_id=vehicle_id,
            card_id=card_id,
            node_id=node_id,
            product_id=product_id,
            quantity_litres=quantity_litres,
            unit_price=unit_price,
            total_amount=total_amount,
            status=AuthStatus.CAPTURED,
        )
        session.add(auth)

        new_balance = acct.current_balance + total_amount
        acct.current_balance = new_balance

        ledger = B2BLedgerEntry(
            tenant_id=tenant_id,
            account_id=account_id,
            entry_date=date.today(),
            entry_type=B2BLedgerEntryType.DISPENSE,
            document_number=auth_code,
            debit_amount=total_amount,
            credit_amount=Decimal("0.0000"),
            running_balance=new_balance,
            description=f"Fleet dispense {quantity_litres}L @ ₹{unit_price}/L",
        )
        session.add(ledger)
        await session.flush()
        await session.refresh(auth)
        return auth

    async def record_b2b_payment(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        account_id: uuid.UUID,
        amount: Decimal,
        reference_number: str,
    ) -> B2BLedgerEntry:
        """Record payment settlement from B2B corporate customer."""
        acct_res = await session.execute(
            select(B2BAccount).where(B2BAccount.tenant_id == tenant_id, B2BAccount.id == account_id)
        )
        acct = acct_res.scalar_one_or_none()
        if not acct:
            raise CommercialError("B2B account not found")
        if amount <= 0:
            raise CommercialError("Payment amount must be positive")

        new_balance = acct.current_balance - amount
        acct.current_balance = new_balance

        entry = B2BLedgerEntry(
            tenant_id=tenant_id,
            account_id=account_id,
            entry_date=date.today(),
            entry_type=B2BLedgerEntryType.PAYMENT,
            document_number=reference_number,
            debit_amount=Decimal("0.0000"),
            credit_amount=amount,
            running_balance=new_balance,
            description=f"B2B payment settlement ({reference_number})",
        )
        session.add(entry)
        await session.flush()
        await session.refresh(entry)
        return entry

    async def list_authorizations(
        self, session: AsyncSession, tenant_id: uuid.UUID, account_id: Optional[uuid.UUID] = None
    ) -> List[FleetDispenseAuthorization]:
        query = select(FleetDispenseAuthorization).where(FleetDispenseAuthorization.tenant_id == tenant_id)
        if account_id:
            query = query.where(FleetDispenseAuthorization.account_id == account_id)
        res = await session.execute(query.order_by(FleetDispenseAuthorization.created_at.desc()))
        return list(res.scalars().all())

    async def get_b2b_ledger(
        self, session: AsyncSession, tenant_id: uuid.UUID, account_id: uuid.UUID
    ) -> List[B2BLedgerEntry]:
        res = await session.execute(
            select(B2BLedgerEntry)
            .where(B2BLedgerEntry.tenant_id == tenant_id, B2BLedgerEntry.account_id == account_id)
            .order_by(B2BLedgerEntry.created_at.desc())
        )
        return list(res.scalars().all())
