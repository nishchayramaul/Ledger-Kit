from datetime import datetime, timezone
from http import HTTPStatus
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.error import DuplicateExternalRef, TransferNotFound
from app.models.enums import NormalBalance
from app.models.idempotency_key import IdempotencyKey
from app.models.transfer import Transfer
from app.repositories.transfers_repository import find_transfer_by_id, insert_posted_transfer
from app.schemas.journal_entry import JournalEntryCreate, PostingCreate
from app.schemas.transfer import TransferCreate, TransferResponse
from app.services.idempotency_service import finish_idempotency_key
from app.services.journal_entry_service import add_journal_entry


# the transfer, its entry and both postings are committed together or not at all
def create_transfer(
    db: Session,
    tenant_id: UUID,
    transfer: TransferCreate,
    claimed_key: IdempotencyKey | None = None,
) -> Transfer:
    try:
        entry = add_journal_entry(db, tenant_id, build_transfer_entry(transfer))
        created = insert_posted_transfer(db, tenant_id, transfer, entry.id)
        if claimed_key is not None:
            response_body = TransferResponse.model_validate(created).model_dump(mode="json")
            finish_idempotency_key(db, claimed_key, HTTPStatus.CREATED, response_body)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if "uq_journal_entries_tenant_external_ref" in str(error.orig):
            raise DuplicateExternalRef(
                f"External reference {transfer.external_ref} already exists"
            ) from error
        raise
    return created


def get_transfer(db: Session, tenant_id: UUID, transfer_id: UUID) -> Transfer:
    transfer = find_transfer_by_id(db, tenant_id, transfer_id)
    if transfer is None:
        raise TransferNotFound(f"Transfer {transfer_id} not found")
    return transfer


# the source account is debited and the destination account is credited
def build_transfer_entry(transfer: TransferCreate) -> JournalEntryCreate:
    return JournalEntryCreate(
        description=transfer.description,
        external_ref=transfer.external_ref,
        effective_at=transfer.effective_at or datetime.now(timezone.utc),
        postings=[
            PostingCreate(
                account_id=transfer.from_account_id,
                direction=NormalBalance.DEBIT,
                amount=transfer.amount,
                currency=transfer.currency,
            ),
            PostingCreate(
                account_id=transfer.to_account_id,
                direction=NormalBalance.CREDIT,
                amount=transfer.amount,
                currency=transfer.currency,
            ),
        ],
    )
