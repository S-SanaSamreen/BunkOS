"""Network domain business logic and partner management services (NET)."""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.net.models import (
    AgreementStatus,
    AgreementType,
    BankGuarantee,
    CreditProfile,
    CreditProfileStatus,
    GuaranteeStatus,
    PartnerAgreement,
    SecurityDeposit,
    TerritoryOutletMapping,
)


class NetworkError(Exception):
    """Domain error in Network operations."""
    pass


class NetworkService:
    async def create_agreement(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        relationship_id: uuid.UUID,
        agreement_number: str,
        agreement_type: AgreementType,
        validity_start: date,
        validity_end: Optional[date] = None,
        product_scope: Optional[List[uuid.UUID]] = None,
        terms_and_conditions: Optional[str] = None,
    ) -> PartnerAgreement:
        """Create and activate an effective-dated partner agreement."""
        agreement = PartnerAgreement(
            tenant_id=tenant_id,
            relationship_id=relationship_id,
            agreement_number=agreement_number,
            agreement_type=agreement_type,
            status=AgreementStatus.ACTIVE,
            validity_start=validity_start,
            validity_end=validity_end,
            product_scope=product_scope or [],
            terms_and_conditions=terms_and_conditions,
        )
        session.add(agreement)
        await session.flush()
        return agreement

    async def get_active_agreement(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        relationship_id: uuid.UUID,
        at_date: Optional[date] = None,
    ) -> Optional[PartnerAgreement]:
        """Fetch active agreement valid at a specific date."""
        check_date = at_date or date.today()
        query = select(PartnerAgreement).where(
            PartnerAgreement.tenant_id == tenant_id,
            PartnerAgreement.relationship_id == relationship_id,
            PartnerAgreement.status == AgreementStatus.ACTIVE,
            PartnerAgreement.validity_start <= check_date,
            (PartnerAgreement.validity_end.is_(None) | (PartnerAgreement.validity_end >= check_date)),
        )
        res = await session.execute(query)
        return res.scalar_one_or_none()

    async def set_credit_profile(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        partner_id: uuid.UUID,
        credit_limit: Decimal,
        credit_days: int = 15,
        temp_limit: Optional[Decimal] = None,
        temp_expiry: Optional[date] = None,
    ) -> CreditProfile:
        """Create or update trading partner credit terms and limit."""
        query = select(CreditProfile).where(
            CreditProfile.tenant_id == tenant_id,
            CreditProfile.partner_id == partner_id,
        )
        res = await session.execute(query)
        profile = res.scalar_one_or_none()

        if profile:
            profile.credit_limit = credit_limit
            profile.credit_days = credit_days
            profile.temporary_enhancement_limit = temp_limit
            profile.enhancement_expiry = temp_expiry
        else:
            profile = CreditProfile(
                tenant_id=tenant_id,
                partner_id=partner_id,
                credit_limit=credit_limit,
                credit_days=credit_days,
                temporary_enhancement_limit=temp_limit,
                enhancement_expiry=temp_expiry,
                status=CreditProfileStatus.ACTIVE,
            )
            session.add(profile)

        await session.flush()
        return profile

    async def get_effective_credit_limit(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        partner_id: uuid.UUID,
    ) -> Decimal:
        """Calculate effective credit limit including temporary enhancement if active."""
        query = select(CreditProfile).where(
            CreditProfile.tenant_id == tenant_id,
            CreditProfile.partner_id == partner_id,
        )
        res = await session.execute(query)
        profile = res.scalar_one_or_none()
        if not profile or profile.status != CreditProfileStatus.ACTIVE or profile.is_blocked_overdue:
            return Decimal("0.0000")

        total_limit = profile.credit_limit
        today = date.today()
        if profile.temporary_enhancement_limit and profile.enhancement_expiry and profile.enhancement_expiry >= today:
            total_limit += profile.temporary_enhancement_limit
        return total_limit

    async def register_bank_guarantee(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        partner_id: uuid.UUID,
        bg_number: str,
        issuing_bank: str,
        amount: Decimal,
        valid_from: date,
        expiry_date: date,
        claim_period_days: int = 30,
    ) -> BankGuarantee:
        """Register a bank guarantee for credit coverage."""
        bg = BankGuarantee(
            tenant_id=tenant_id,
            partner_id=partner_id,
            bg_number=bg_number,
            issuing_bank=issuing_bank,
            amount=amount,
            valid_from=valid_from,
            expiry_date=expiry_date,
            claim_period_days=claim_period_days,
            status=GuaranteeStatus.ACTIVE,
        )
        session.add(bg)
        await session.flush()
        return bg

    async def register_security_deposit(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        partner_id: uuid.UUID,
        reference_number: str,
        amount: Decimal,
        deposit_date: date,
        interest_bearing: bool = False,
        interest_rate: Optional[Decimal] = None,
    ) -> SecurityDeposit:
        """Register a cash/fixed security deposit."""
        deposit = SecurityDeposit(
            tenant_id=tenant_id,
            partner_id=partner_id,
            reference_number=reference_number,
            amount=amount,
            deposit_date=deposit_date,
            interest_bearing=interest_bearing,
            interest_rate=interest_rate,
            status=GuaranteeStatus.ACTIVE,
        )
        session.add(deposit)
        await session.flush()
        return deposit

    async def assign_territory(
        self,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        region_id: uuid.UUID,
        node_id: uuid.UUID,
        effective_from: date,
        effective_to: Optional[date] = None,
    ) -> TerritoryOutletMapping:
        """Map an operational node (outlet/dealer) to a territory region."""
        mapping = TerritoryOutletMapping(
            tenant_id=tenant_id,
            region_id=region_id,
            node_id=node_id,
            effective_from=effective_from,
            effective_to=effective_to,
            is_active=True,
        )
        session.add(mapping)
        await session.flush()
        return mapping
