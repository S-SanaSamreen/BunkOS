"""0017b - Fix blend_proportion_pct precision (Phase 5 fixup).

Widens batch_genealogy_links.blend_proportion_pct from NUMERIC(6,4) to
NUMERIC(7,4) to allow the value 100.0000 (100% single-source batch).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0017b_fix_blend_pct"
down_revision = "0017_refinery_trade"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "batch_genealogy_links",
        "blend_proportion_pct",
        type_=sa.Numeric(7, 4),
        existing_type=sa.Numeric(6, 4),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "batch_genealogy_links",
        "blend_proportion_pct",
        type_=sa.Numeric(6, 4),
        existing_type=sa.Numeric(7, 4),
        existing_nullable=True,
    )
