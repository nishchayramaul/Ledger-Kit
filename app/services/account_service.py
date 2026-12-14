from typing import Any
from uuid import UUID

from sqlakeyset import BadBookmark
from sqlalchemy import Row
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.error import (
    AccountNotFound,
    DuplicateAccountCode,
    DuplicateExternalRef,
    InvalidCursor,
)
from app.models.account import Account
from app.models.enums import AccountType
from app.repositories.account_balance_repository import find_account_balance
from app.repositories.account_repository import (
    build_account_search,
    find_account_by_id,
    find_accounts_page,
    insert_account,
)
from app.schemas.account import AccountCreate


def create_account(db: Session, tenant_id: UUID, account: AccountCreate) -> Account:
    try:
        created = insert_account(db, tenant_id, account)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if "uq_accounts_tenant_code" in str(error.orig):
            raise DuplicateAccountCode(f"Account code {account.code} already exists") from error
        if "uq_accounts_tenant_external_ref" in str(error.orig):
            raise DuplicateExternalRef(
                f"External reference {account.external_ref} already exists"
            ) from error
        raise
    return created


def get_account(db: Session, tenant_id: UUID, account_id: UUID) -> Account:
    account = find_account_by_id(db, tenant_id, account_id)
    if account is None:
        raise AccountNotFound(f"Account {account_id} not found")
    return account


def get_account_balance(db: Session, tenant_id: UUID, account_id: UUID) -> Row[Any]:
    balance = find_account_balance(db, tenant_id, account_id)
    if balance is None:
        raise AccountNotFound(f"Account {account_id} not found")
    return balance


def search_accounts(
    db: Session,
    tenant_id: UUID,
    account_type: AccountType | None,
    currency: str | None,
    limit: int,
    cursor: str | None,
) -> tuple[list[Account], str | None]:
    statement = build_account_search(tenant_id, account_type, currency)
    try:
        return find_accounts_page(db, statement, limit, cursor)
    except BadBookmark as error:
        raise InvalidCursor("Cursor is not valid; use next_cursor from a previous page") from error
