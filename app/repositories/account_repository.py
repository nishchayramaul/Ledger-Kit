from typing import Any
from uuid import UUID

from sqlakeyset import select_page
from sqlalchemy import Select, insert, select
from sqlalchemy.orm import Session

from app.models.account import Account
from app.models.enums import AccountType
from app.schemas.account import AccountCreate


def insert_account(db: Session, tenant_id: UUID, account: AccountCreate) -> Account:
    statement = (
        insert(Account)
        .values(
            tenant_id=tenant_id,
            code=account.code,
            name=account.name,
            type=account.type.value,
            currency=account.currency,
            overdraft_policy=account.overdraft_policy.value,
            overdraft_limit_minor=int(account.overdraft_limit) if account.overdraft_limit else None,
            external_ref=account.external_ref,
        )
        .returning(Account)
    )
    return db.scalars(statement).one()


def find_account_by_id(db: Session, tenant_id: UUID, account_id: UUID) -> Account | None:
    statement = select(Account).where(Account.tenant_id == tenant_id, Account.id == account_id)
    return db.scalars(statement).one_or_none()


def find_accounts_by_ids(db: Session, tenant_id: UUID, account_ids: set[UUID]) -> list[Account]:
    statement = select(Account).where(Account.tenant_id == tenant_id, Account.id.in_(account_ids))
    return list(db.scalars(statement))


def build_account_search(
    tenant_id: UUID, account_type: AccountType | None, currency: str | None
) -> Select[Any]:
    statement = select(Account).where(Account.tenant_id == tenant_id).order_by(Account.code)
    if account_type is not None:
        statement = statement.where(Account.type == account_type.value)
    if currency is not None:
        statement = statement.where(Account.currency == currency)
    return statement


# returns one page of accounts and the cursor for the next page (None on the last page)
def find_accounts_page(
    db: Session, statement: Select[Any], limit: int, cursor: str | None
) -> tuple[list[Account], str | None]:
    page = select_page(db, statement, per_page=limit, page=cursor)
    next_cursor = page.paging.bookmark_next if page.paging.has_next else None
    return [row[0] for row in page], next_cursor
