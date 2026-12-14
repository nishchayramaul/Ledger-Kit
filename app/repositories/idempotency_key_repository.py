from typing import Any, cast
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session

from app.models.enums import IdempotencyKeyStatus
from app.models.idempotency_key import IdempotencyKey


# returns the new row, or None when the tenant already has this key
def insert_idempotency_key(
    db: Session, tenant_id: UUID, key: str, request_hash: str
) -> IdempotencyKey | None:
    statement = (
        insert(IdempotencyKey)
        .values(
            tenant_id=tenant_id,
            key=key,
            request_hash=request_hash,
            status=IdempotencyKeyStatus.IN_PROGRESS.value,
        )
        .on_conflict_do_nothing(constraint="uq_idempotency_keys_tenant_key")
        .returning(IdempotencyKey)
    )
    return db.scalars(statement).one_or_none()


def find_idempotency_key(db: Session, tenant_id: UUID, key: str) -> IdempotencyKey | None:
    statement = select(IdempotencyKey).where(
        IdempotencyKey.tenant_id == tenant_id, IdempotencyKey.key == key
    )
    return db.scalars(statement).one_or_none()


# gives an abandoned in-progress key a new lock token; None if another request took it first
def take_over_idempotency_key(
    db: Session, key_id: UUID, seen_lock_token: UUID
) -> IdempotencyKey | None:
    statement = (
        update(IdempotencyKey)
        .where(
            IdempotencyKey.id == key_id,
            IdempotencyKey.lock_token == seen_lock_token,
            IdempotencyKey.status == IdempotencyKeyStatus.IN_PROGRESS.value,
        )
        .values(lock_token=func.gen_random_uuid(), locked_at=func.now())
        .returning(IdempotencyKey)
        .execution_options(populate_existing=True)
    )
    return db.scalars(statement).one_or_none()


# restarts an expired key as if it were new; None if another request reset it first
def reset_expired_idempotency_key(
    db: Session, key_id: UUID, seen_lock_token: UUID, request_hash: str
) -> IdempotencyKey | None:
    statement = (
        update(IdempotencyKey)
        .where(IdempotencyKey.id == key_id, IdempotencyKey.lock_token == seen_lock_token)
        .values(
            request_hash=request_hash,
            status=IdempotencyKeyStatus.IN_PROGRESS.value,
            lock_token=func.gen_random_uuid(),
            locked_at=func.now(),
            response_status=None,
            response_body=None,
            created_at=func.now(),
        )
        .returning(IdempotencyKey)
        .execution_options(populate_existing=True)
    )
    return db.scalars(statement).one_or_none()


# saves the response only if this request still holds the key; False if it was taken over
def complete_idempotency_key(
    db: Session,
    key_id: UUID,
    lock_token: UUID,
    response_status: int,
    response_body: dict[str, Any],
) -> bool:
    statement = (
        update(IdempotencyKey)
        .where(
            IdempotencyKey.id == key_id,
            IdempotencyKey.lock_token == lock_token,
            IdempotencyKey.status == IdempotencyKeyStatus.IN_PROGRESS.value,
        )
        .values(
            status=IdempotencyKeyStatus.DONE.value,
            response_status=response_status,
            response_body=response_body,
        )
        .returning(IdempotencyKey.id)
    )
    return db.scalars(statement).one_or_none() is not None


# frees the key only if this request still holds it; False if it was taken over
def delete_idempotency_key(db: Session, key_id: UUID, lock_token: UUID) -> bool:
    statement = (
        delete(IdempotencyKey)
        .where(IdempotencyKey.id == key_id, IdempotencyKey.lock_token == lock_token)
        .returning(IdempotencyKey.id)
    )
    return db.scalars(statement).one_or_none() is not None


# returns how many keys were deleted
def delete_expired_idempotency_keys(db: Session, ttl_hours: int) -> int:
    statement = (
        delete(IdempotencyKey)
        .where(IdempotencyKey.created_at < func.now() - func.make_interval(0, 0, 0, 0, ttl_hours))
        .execution_options(synchronize_session=False)
    )
    result = cast(CursorResult[Any], db.execute(statement))
    return result.rowcount
