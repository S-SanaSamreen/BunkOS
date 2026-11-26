"""Tests for Master Data and Unit of Measure Conversion Engine (SRS §5.15 PLT-03, §7 BR-12).

Verifies:
- High-precision Decimal conversions across SRS units (L, KL, BBL, M3, KG, MT).
- Enforcement of BR-12 (recording original quantity, standardized quantity, and factor).
- Cross-dimension conversion using approved reference density (Volume <-> Mass).
- Rejection of incompatible conversions without density.
- Database persistence of Products and Product Grades with RLS tenant isolation.
"""

from decimal import Decimal
import uuid
import pytest
from sqlalchemy import select

from app.core.database import tenant_session
from app.domains.master_data.models import (
    Product,
    ProductCategory,
    ProductGrade,
    UnitOfMeasure,
)
from app.domains.master_data.uom_service import (
    IncompatibleUoMError,
    UoMConversionEngine,
    UnknownUoMError,
)
from app.domains.platform.models import Tenant, TenantType


@pytest.fixture
def tenant_a_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
def tenant_b_id() -> uuid.UUID:
    return uuid.uuid4()


def test_volume_to_volume_conversions():
    """Tests exact conversions within the volume dimension."""
    # 1. Litres to Kilolitres
    res_kl = UoMConversionEngine.convert_quantity(
        quantity=Decimal("15000.00"),
        from_uom="L",
        to_uom="KL",
    )
    assert res_kl.original_quantity == Decimal("15000.0000")
    assert res_kl.original_uom == "L"
    assert res_kl.standardized_quantity == Decimal("15.0000")
    assert res_kl.standardized_uom == "KL"
    assert res_kl.conversion_factor_used == Decimal("0.00100000")

    # 2. Barrels to Litres (1 BBL = 158.987295 L)
    res_bbl_to_l = UoMConversionEngine.convert_quantity(
        quantity=Decimal("10.0"),
        from_uom="BBL",
        to_uom="L",
    )
    assert res_bbl_to_l.standardized_quantity == Decimal("1589.8730")

    # 3. Litres to Cubic Metres (1 M3 = 1,000 L)
    res_m3 = UoMConversionEngine.convert_quantity(
        quantity=Decimal("2500.00"),
        from_uom="L",
        to_uom="M3",
    )
    assert res_m3.standardized_quantity == Decimal("2.5000")


def test_mass_to_mass_conversions():
    """Tests exact conversions within the mass dimension."""
    # Metric Tonnes to Kilograms
    res = UoMConversionEngine.convert_quantity(
        quantity=Decimal("5.250"),
        from_uom="MT",
        to_uom="KG",
    )
    assert res.original_quantity == Decimal("5.2500")
    assert res.standardized_quantity == Decimal("5250.0000")
    assert res.conversion_factor_used == Decimal("1000.00000000")


def test_cross_dimensional_volume_to_mass_with_density():
    """Tests cross-dimensional conversion between volume and mass using reference density."""
    # High Speed Diesel: density = 0.8350 kg/L at 15°C
    diesel_density = Decimal("0.8350")
    # 10,000 Litres of Diesel converted to Metric Tonnes (MT)
    # Mass = 10,000 * 0.8350 = 8,350 kg = 8.35 MT
    res_diesel = UoMConversionEngine.convert_quantity(
        quantity=Decimal("10000.0"),
        from_uom="L",
        to_uom="MT",
        reference_density_kg_per_l=diesel_density,
    )
    assert res_diesel.original_quantity == Decimal("10000.0000")
    assert res_diesel.original_uom == "L"
    assert res_diesel.standardized_quantity == Decimal("8.3500")
    assert res_diesel.standardized_uom == "MT"
    assert res_diesel.conversion_factor_used == Decimal("0.00083500")

    # Reverse: 8.35 MT of Diesel converted back to Litres
    res_reverse = UoMConversionEngine.convert_quantity(
        quantity=Decimal("8.35"),
        from_uom="MT",
        to_uom="L",
        reference_density_kg_per_l=diesel_density,
    )
    assert res_reverse.standardized_quantity == Decimal("10000.0000")


def test_incompatible_conversion_without_density_raises():
    """Proves attempting volume to mass conversion without reference density is blocked."""
    with pytest.raises(IncompatibleUoMError) as exc_info:
        UoMConversionEngine.convert_quantity(
            quantity=Decimal("1000.0"),
            from_uom="L",
            to_uom="KG",
            reference_density_kg_per_l=None,
        )
    assert "requires an approved reference density" in str(exc_info.value)


def test_unknown_uom_raises():
    """Proves unknown units of measure are rejected."""
    with pytest.raises(UnknownUoMError):
        UoMConversionEngine.convert_quantity(
            quantity=Decimal("100.0"),
            from_uom="GALLON_UK",
            to_uom="L",
        )


@pytest.mark.asyncio
async def test_product_master_persistence_and_rls(tenant_a_id: uuid.UUID, tenant_b_id: uuid.UUID):
    """Proves Products and Grades persist correctly and adhere to PostgreSQL RLS isolation."""
    prod_id = uuid.uuid4()
    grade_id = uuid.uuid4()

    # Seed Tenant A Product & Grade
    async with tenant_session(tenant_a_id) as session:
        session.add(Tenant(id=tenant_a_id, name="OMC A", slug=f"omca-{tenant_a_id.hex[:6]}", tenant_type=TenantType.OMC))
        await session.flush()

        product = Product(
            id=prod_id,
            tenant_id=tenant_a_id,
            code="HSD",
            name="High Speed Diesel",
            category=ProductCategory.HIGH_SPEED_DIESEL,
            default_uom_code="L",
            standard_uom_code="KL",
        )
        session.add(product)
        await session.flush()

        grade = ProductGrade(
            id=grade_id,
            product_id=prod_id,
            tenant_id=tenant_a_id,
            code="HSD-BSVI",
            name="High Speed Diesel BS-VI",
            specification="IS 1460:2020",
            reference_density_kg_per_l=Decimal("0.8350"),
            reference_temp_celsius=Decimal("15.0"),
        )
        session.add(grade)
        await session.flush()

    # Query as Tenant A: Product and Grade visible
    async with tenant_session(tenant_a_id) as session:
        p_res = await session.execute(select(Product).where(Product.id == prod_id))
        fetched_p = p_res.scalar_one_or_none()
        assert fetched_p is not None
        assert fetched_p.name == "High Speed Diesel"

        g_res = await session.execute(select(ProductGrade).where(ProductGrade.id == grade_id))
        fetched_g = g_res.scalar_one_or_none()
        assert fetched_g is not None
        assert fetched_g.reference_density_kg_per_l == Decimal("0.8350")

    # Seed Tenant B
    async with tenant_session(tenant_b_id) as session:
        session.add(Tenant(id=tenant_b_id, name="OMC B", slug=f"omcb-{tenant_b_id.hex[:6]}", tenant_type=TenantType.OMC))

    # Query as Tenant B: Tenant A Product and Grade are completely invisible (RLS)
    async with tenant_session(tenant_b_id) as session:
        p_res_b = await session.execute(select(Product).where(Product.id == prod_id))
        assert p_res_b.scalar_one_or_none() is None

        g_res_b = await session.execute(select(ProductGrade).where(ProductGrade.id == grade_id))
        assert g_res_b.scalar_one_or_none() is None
