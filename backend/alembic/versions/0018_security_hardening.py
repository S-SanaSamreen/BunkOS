"""0018 - Sprint 1 security hardening.

Adds to users table:
  - failed_login_attempts (INTEGER, default 0)
  - locked_until (TIMESTAMPTZ, nullable)
  - mfa_secret (VARCHAR, nullable)
  - mfa_enabled (BOOLEAN, default false)

Creates password_reset_tokens table.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0018_security_hardening"
down_revision = "0017b_fix_blend_pct"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Extend users table
    op.add_column("users", sa.Column("failed_login_attempts", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("users", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("mfa_secret", sa.String(64), nullable=True))
    op.add_column("users", sa.Column("mfa_enabled", sa.Boolean(), nullable=False, server_default="false"))

    # Password reset tokens
    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.dialects.postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.dialects.postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("token_hash", sa.String(255), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("password_reset_tokens")
    op.drop_column("users", "mfa_enabled")
    op.drop_column("users", "mfa_secret")
    op.drop_column("users", "locked_until")
    op.drop_column("users", "failed_login_attempts")
