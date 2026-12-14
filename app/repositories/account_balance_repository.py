from collections.abc import Iterable
from typing import Any
from uuid import UUID

from sqlalchemy import Row, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.account_balance import AccountBalance


# adds a zero balance row for accounts that have none; sorted so concurrent first postings
# wait on each other in the same order
def create_missing_account_balances(
    db: Session, tenant_id: UUID, account_ids: Iterable[UUID]
) -> None:
    rows = [
        {"account_id": account_id, "tenant_id": tenant_id} for account_id in sorted(account_ids)
    ]
    db.execute(
        insert(AccountBalance).values(rows).on_conflict_do_nothing(index_elements=["account_id"])
    )


# locks the balance rows in account id order; other transactions wait until this one ends
def lock_account_balances(db: Session, account_ids: Iterable[UUID]) -> list[AccountBalance]:
    statement = (
        select(AccountBalance)
        .where(AccountBalance.account_id.in_(list(account_ids)))
        .order_by(AccountBalance.account_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return list(db.scalars(statement))


def add_to_account_balance(db: Session, account_id: UUID, amount_minor: int) -> None:
    db.execute(
        update(AccountBalance)
        .where(AccountBalance.account_id == account_id)
        .values(posted_minor=AccountBalance.posted_minor + amount_minor, updated_at=func.now())
        .execution_options(synchronize_session=False)
    )


# one row with the account's currency and balances; 0 and no updated_at before its first posting
def find_account_balance(db: Session, tenant_id: UUID, account_id: UUID) -> Row[Any] | None:
    statement = (
        select(
            Account.id.label("account_id"),
            Account.currency,
            func.coalesce(AccountBalance.posted_minor, 0).label("posted_minor"),
            # equals posted until holds arrive in LK-28
            func.coalesce(AccountBalance.posted_minor, 0).label("available_minor"),
            AccountBalance.updated_at,
        )
        .outerjoin(AccountBalance, AccountBalance.account_id == Account.id)
        .where(Account.tenant_id == tenant_id, Account.id == account_id)
    )
    return db.execute(statement).one_or_none()
