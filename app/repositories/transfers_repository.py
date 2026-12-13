from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import TransferStatus
from app.models.transfer import Transfer
from app.schemas.transfer import TransferCreate


def insert_posted_transfer(
    db: Session, tenant_id: UUID, transfer: TransferCreate, entry_id: UUID
) -> Transfer:
    posted_transfer = Transfer(
        tenant_id=tenant_id,
        from_account_id=transfer.from_account_id,
        to_account_id=transfer.to_account_id,
        amount_minor=int(transfer.amount),
        currency=transfer.currency,
        description=transfer.description,
        external_ref=transfer.external_ref,
        mode=transfer.mode.value,
        status=TransferStatus.POSTED.value,
        entry_id=entry_id,
    )
    db.add(posted_transfer)
    db.flush()
    return posted_transfer


def find_transfer_by_id(db: Session, tenant_id: UUID, transfer_id: UUID) -> Transfer | None:
    statement = select(Transfer).where(Transfer.tenant_id == tenant_id, Transfer.id == transfer_id)
    return db.scalars(statement).one_or_none()
