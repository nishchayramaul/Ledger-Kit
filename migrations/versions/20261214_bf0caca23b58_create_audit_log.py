"""create audit log

Revision ID: bf0caca23b58
Revises: d8cecb186dbf
Create Date: 2026-12-14 18:10:27.307443
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "bf0caca23b58"
down_revision: str | Sequence[str] | None = "d8cecb186dbf"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "audit_log",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tenant_id", sa.Uuid(), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("actor", sa.String(200), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("target_type", sa.Text(), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("before", postgresql.JSONB(), nullable=False),
        sa.Column("after", postgresql.JSONB(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(
        "ix_audit_log_tenant_target_at",
        "audit_log",
        ["tenant_id", "target_type", "target_id", "at"],
    )


def downgrade() -> None:
    op.drop_index("ix_audit_log_tenant_target_at", table_name="audit_log")
    op.drop_table("audit_log")
