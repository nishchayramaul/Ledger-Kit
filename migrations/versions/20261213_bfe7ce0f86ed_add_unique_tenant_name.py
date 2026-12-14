"""add unique tenant name

Revision ID: bfe7ce0f86ed
Revises: c162ed20a005
Create Date: 2026-12-13 11:14:59.348668
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "bfe7ce0f86ed"
down_revision: str | Sequence[str] | None = "c162ed20a005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# databases that applied 0001 before uq_tenants_name was added to it lack the constraint;
# fresh databases already have it from 0001
def upgrade() -> None:
    existing = sa.inspect(op.get_bind()).get_unique_constraints("tenants")
    if "uq_tenants_name" not in {constraint["name"] for constraint in existing}:
        op.create_unique_constraint("uq_tenants_name", "tenants", ["name"])


def downgrade() -> None:
    op.drop_constraint("uq_tenants_name", "tenants", type_="unique")
