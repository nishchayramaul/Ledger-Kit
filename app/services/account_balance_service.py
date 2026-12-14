from collections import defaultdict
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.account import Account
from app.repositories.account_balance_repository import (
    add_to_account_balance,
    create_missing_account_balances,
    lock_account_balances,
)
from app.schemas.journal_entry import PostingCreate


# creates missing balance rows, then locks them; call before inserting the entry
def lock_balances_for_postings(db: Session, tenant_id: UUID, account_ids: set[UUID]) -> None:
    create_missing_account_balances(db, tenant_id, account_ids)
    lock_account_balances(db, account_ids)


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


# must run in the same transaction as the postings, after lock_balances_for_postings
def add_postings_to_balances(
    db: Session, postings: list[PostingCreate], accounts: dict[UUID, Account]
) -> None:
    for account_id, amount in sorted(calculate_balance_changes(postings, accounts).items()):
        add_to_account_balance(db, account_id, amount)
