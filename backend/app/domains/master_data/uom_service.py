"""Unit of Measure (UoM) conversion engine enforcing SRS BR-12.

Rules:
- High-precision Decimal calculations (zero binary floating-point drift).
- Supported units: L, KL, BBL, M3 (volume), KG, MT (mass).
- Strict enforcement of BR-12: returns and records original quantity,
  standardized quantity, and conversion factor used.
- Cross-dimensional conversions (Volume <-> Mass) require approved reference density.
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, NamedTuple, Optional

UOM_ROUNDING = Decimal("0.0001")  # 4 decimal places for quantities
FACTOR_ROUNDING = Decimal("0.00000001")  # 8 decimal places for conversion factors


class ConversionResult(NamedTuple):
    original_quantity: Decimal
    original_uom: str
    standardized_quantity: Decimal
    standardized_uom: str
    conversion_factor_used: Decimal


class IncompatibleUoMError(ValueError):
    """Raised when attempting cross-dimension conversion without density."""
    pass


class UnknownUoMError(ValueError):
    """Raised when an unknown UoM code is provided."""
    pass


class UoMConversionEngine:
    """Mathematical conversion engine for petroleum units of measure."""

    # Standard volume factors to Litre (L)
    VOLUME_FACTORS: Dict[str, Decimal] = {
        "L": Decimal("1.0"),
        "KL": Decimal("1000.0"),
        "BBL": Decimal("158.987295"),  # Standard 42 US gallons = 158.987295 L
        "M3": Decimal("1000.0"),
    }

    # Standard mass factors to Kilogram (KG)
    MASS_FACTORS: Dict[str, Decimal] = {
        "KG": Decimal("1.0"),
        "MT": Decimal("1000.0"),  # Metric Tonne = 1000 kg
    }

    @classmethod
    def get_dimension(cls, uom: str) -> str:
        uom_upper = uom.upper()
        if uom_upper in cls.VOLUME_FACTORS:
            return "VOLUME"
        if uom_upper in cls.MASS_FACTORS:
            return "MASS"
        raise UnknownUoMError(f"Unknown unit of measure: {uom}")

    @classmethod
    def convert_quantity(
        cls,
        quantity: Decimal,
        from_uom: str,
        to_uom: str,
        reference_density_kg_per_l: Optional[Decimal] = None,
    ) -> ConversionResult:
        """Convert quantity from one unit to another with exact Decimal precision.

        Enforces BR-12: returns original quantity, standardized quantity,
        and conversion factor used.
        """
        if not isinstance(quantity, Decimal):
            quantity = Decimal(str(quantity))

        from_u = from_uom.upper()
        to_u = to_uom.upper()

        if from_u == to_u:
            quantized_qty = quantity.quantize(UOM_ROUNDING, rounding=ROUND_HALF_UP)
            return ConversionResult(
                original_quantity=quantized_qty,
                original_uom=from_u,
                standardized_quantity=quantized_qty,
                standardized_uom=to_u,
                conversion_factor_used=Decimal("1.0").quantize(FACTOR_ROUNDING),
            )

        dim_from = cls.get_dimension(from_u)
        dim_to = cls.get_dimension(to_u)

        # 1. Volume to Volume
        if dim_from == "VOLUME" and dim_to == "VOLUME":
            factor_from = cls.VOLUME_FACTORS[from_u]
            factor_to = cls.VOLUME_FACTORS[to_u]
            effective_factor = factor_from / factor_to
            converted = quantity * effective_factor

        # 2. Mass to Mass
        elif dim_from == "MASS" and dim_to == "MASS":
            factor_from = cls.MASS_FACTORS[from_u]
            factor_to = cls.MASS_FACTORS[to_u]
            effective_factor = factor_from / factor_to
            converted = quantity * effective_factor

        # 3. Volume to Mass (requires reference density)
        elif dim_from == "VOLUME" and dim_to == "MASS":
            if reference_density_kg_per_l is None or reference_density_kg_per_l <= 0:
                raise IncompatibleUoMError(
                    f"Conversion from volume ({from_u}) to mass ({to_u}) requires an approved reference density."
                )
            # Volume in L
            volume_l = quantity * cls.VOLUME_FACTORS[from_u]
            # Mass in KG = L * (kg/L)
            mass_kg = volume_l * reference_density_kg_per_l
            # Target mass unit
            converted = mass_kg / cls.MASS_FACTORS[to_u]
            effective_factor = (cls.VOLUME_FACTORS[from_u] * reference_density_kg_per_l) / cls.MASS_FACTORS[to_u]

        # 4. Mass to Volume (requires reference density)
        elif dim_from == "MASS" and dim_to == "VOLUME":
            if reference_density_kg_per_l is None or reference_density_kg_per_l <= 0:
                raise IncompatibleUoMError(
                    f"Conversion from mass ({from_u}) to volume ({to_u}) requires an approved reference density."
                )
            # Mass in KG
            mass_kg = quantity * cls.MASS_FACTORS[from_u]
            # Volume in L = KG / (kg/L)
            volume_l = mass_kg / reference_density_kg_per_l
            # Target volume unit
            converted = volume_l / cls.VOLUME_FACTORS[to_u]
            effective_factor = cls.MASS_FACTORS[from_u] / (reference_density_kg_per_l * cls.VOLUME_FACTORS[to_u])

        else:
            raise IncompatibleUoMError(f"Cannot convert between {from_u} and {to_u}")

        return ConversionResult(
            original_quantity=quantity.quantize(UOM_ROUNDING, rounding=ROUND_HALF_UP),
            original_uom=from_u,
            standardized_quantity=converted.quantize(UOM_ROUNDING, rounding=ROUND_HALF_UP),
            standardized_uom=to_u,
            conversion_factor_used=effective_factor.quantize(FACTOR_ROUNDING, rounding=ROUND_HALF_UP),
        )
