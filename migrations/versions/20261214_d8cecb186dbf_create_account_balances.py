"""create account balances

Revision ID: d8cecb186dbf
Revises: b47f6c3d8c31
Create Date: 2026-12-14 17:29:26.530946
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d8cecb186dbf"
down_revision: str | Sequence[str] | None = "b47f6c3d8c31"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "account_balances",
        sa.Column("account_id", sa.Uuid(), sa.ForeignKey("accounts.id"), primary_key=True),
        sa.Column("tenant_id", sa.Uuid(), sa.ForeignKey("tenants.id"), nullable=False),
        sa.Column("posted_minor", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    # existing postings were saved before this table existed; Alembic has no backfill command
    op.execute(
        """
        INSERT INTO account_balances (account_id, tenant_id, posted_minor)
        SELECT accounts.id, accounts.tenant_id,
               SUM(CASE WHEN postings.direction = accounts.normal_balance
                        THEN postings.amount_minor ELSE -postings.amount_minor END)
        FROM accounts
        JOIN postings ON postings.account_id = accounts.id
        GROUP BY accounts.id, accounts.tenant_id
        """
    )


def downgrade() -> None:
    op.drop_table("account_balances")
