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
    InvalidOverdraftLimit,
)
from app.models.account import Account
from app.models.enums import AccountType, OverdraftPolicy
from app.repositories.account_balance_repository import (
    create_missing_account_balances,
    find_account_balance,
    lock_account_balances,
)
from app.repositories.account_repository import (
    build_account_search,
    find_account_by_id,
    find_accounts_page,
    insert_account,
)
from app.repositories.audit_log_repository import insert_audit_log
from app.schemas.account import AccountCreate, AccountUpdate

# who made a change, until API keys name the caller (LK-18)
AUDIT_ACTOR = "api"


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


# locks the account's balance row so the change can't land in the middle of a payment's
# overdraft check; the account and its audit row are committed together
def update_account(
    db: Session, tenant_id: UUID, account_id: UUID, update: AccountUpdate
) -> Account:
    try:
        account = get_account(db, tenant_id, account_id)
        create_missing_account_balances(db, tenant_id, [account_id])
        lock_account_balances(db, [account_id])
        db.refresh(account)
        before, after = apply_account_update(account, update)
        if after:
            insert_audit_log(
                db, tenant_id, AUDIT_ACTOR, "account.updated", "account", account_id, before, after
            )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise
    return account


# sets the new values on the account and returns only the fields that changed, before and after
def apply_account_update(
    account: Account, update: AccountUpdate
) -> tuple[dict[str, str | None], dict[str, str | None]]:
    new_policy = update.overdraft_policy or OverdraftPolicy(account.overdraft_policy)
    new_limit = find_new_overdraft_limit(account, update, new_policy)
    old_values = {
        "name": account.name,
        "overdraft_policy": account.overdraft_policy,
        "overdraft_limit": str(account.overdraft_limit_minor)
        if account.overdraft_limit_minor
        else None,
    }
    new_values = {
        "name": update.name or account.name,
        "overdraft_policy": new_policy.value,
        "overdraft_limit": str(new_limit) if new_limit else None,
    }
    changed = [field for field in new_values if new_values[field] != old_values[field]]

    account.name = update.name or account.name
    account.overdraft_policy = new_policy.value
    account.overdraft_limit_minor = new_limit
    return (
        {field: old_values[field] for field in changed},
        {field: new_values[field] for field in changed},
    )


# switching away from 'limit' clears the limit; 'limit' always needs one
def find_new_overdraft_limit(
    account: Account, update: AccountUpdate, new_policy: OverdraftPolicy
) -> int | None:
    if "overdraft_limit" in update.model_fields_set:
        new_limit = int(update.overdraft_limit) if update.overdraft_limit else None
    elif new_policy == OverdraftPolicy.LIMIT:
        new_limit = account.overdraft_limit_minor
    else:
        new_limit = None
    if new_policy == OverdraftPolicy.LIMIT and new_limit is None:
        raise InvalidOverdraftLimit("overdraft_limit is required when overdraft_policy is 'limit'")
    if new_policy != OverdraftPolicy.LIMIT and new_limit is not None:
        raise InvalidOverdraftLimit(
            "overdraft_limit is only allowed when overdraft_policy is 'limit'"
        )
    return new_limit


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
