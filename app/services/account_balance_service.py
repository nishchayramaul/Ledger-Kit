from collections import defaultdict
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.error import InsufficientFunds
from app.models.account import Account
from app.models.enums import OverdraftPolicy
from app.repositories.account_balance_repository import (
    add_to_account_balance,
    create_missing_account_balances,
    lock_account_balances,
)
from app.schemas.journal_entry import PostingCreate


# creates missing balance rows, then locks them; returns each account's current balance
def lock_balances_for_postings(
    db: Session, tenant_id: UUID, account_ids: set[UUID]
) -> dict[UUID, int]:
    create_missing_account_balances(db, tenant_id, account_ids)
    return {
        balance.account_id: balance.posted_minor
        for balance in lock_account_balances(db, account_ids)
    }


# a posting on the account's normal side raises its balance, the other side lowers it
def calculate_balance_changes(
    postings: list[PostingCreate], accounts: dict[UUID, Account]
) -> dict[UUID, int]:
    changes: dict[UUID, int] = defaultdict(int)
    for posting in postings:
        amount = int(posting.amount)
        if posting.direction.value == accounts[posting.account_id].normal_balance:
            changes[posting.account_id] += amount
        else:
            changes[posting.account_id] -= amount
    return dict(changes)


# None means the account may go negative without limit
def find_lowest_allowed_balance(account: Account) -> int | None:
    if account.overdraft_policy == OverdraftPolicy.ALLOW:
        return None
    if account.overdraft_policy == OverdraftPolicy.LIMIT and account.overdraft_limit_minor:
        return -account.overdraft_limit_minor
    return 0


# accounts whose balance goes down and would end below their lowest allowed balance
def find_overdraft_breaches(
    balances: dict[UUID, int], changes: dict[UUID, int], accounts: dict[UUID, Account]
) -> list[dict[str, str]]:
    breaches = []
    for account_id, change in sorted(changes.items()):
        lowest_allowed = find_lowest_allowed_balance(accounts[account_id])
        if change >= 0 or lowest_allowed is None:
            continue
        if balances[account_id] + change < lowest_allowed:
            breaches.append(
                {
                    "account_id": str(account_id),
                    "balance": str(balances[account_id]),
                    "change": str(change),
                    "lowest_allowed": str(lowest_allowed),
                }
            )
    return breaches


# call after lock_balances_for_postings; re-reads the policies so a change committed
# while this request waited for the lock is used
def check_overdraft_policies(
    db: Session, balances: dict[UUID, int], changes: dict[UUID, int], accounts: dict[UUID, Account]
) -> None:
    for account_id, change in changes.items():
        if change < 0:
            db.refresh(accounts[account_id], ["overdraft_policy", "overdraft_limit_minor"])
    breaches = find_overdraft_breaches(balances, changes, accounts)
    if breaches:
        raise InsufficientFunds(
            f"Payment would take {len(breaches)} account(s) below the lowest allowed balance",
            accounts=breaches,
        )


# must run in the same transaction as the postings, after lock_balances_for_postings
def add_changes_to_balances(db: Session, changes: dict[UUID, int]) -> None:
    for account_id, change in sorted(changes.items()):
        add_to_account_balance(db, account_id, change)
