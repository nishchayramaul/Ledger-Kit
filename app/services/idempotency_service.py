import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.error import IdempotencyInProgress, IdempotencyMismatch
from app.models.enums import IdempotencyKeyStatus
from app.models.idempotency_key import IdempotencyKey
from app.repositories.idempotency_key_repository import (
    complete_idempotency_key,
    delete_idempotency_key,
    find_idempotency_key,
    insert_idempotency_key,
    reset_expired_idempotency_key,
    take_over_idempotency_key,
)


# same method, path and body give the same hash, whatever the JSON field order
def hash_request(method: str, body: BaseModel, path: str) -> str:
    payload = {"method": method, "path": path, "body": body.model_dump(mode="json")}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


# returns a key this request now owns, or a done key to replay; committed before any money moves
def claim_idempotency_key(
    db: Session, tenant_id: UUID, key: str, request_hash: str
) -> IdempotencyKey:
    try:
        claimed = insert_idempotency_key(db, tenant_id, key, request_hash)
        if claimed is None:
            claimed = check_existing_idempotency_key(db, tenant_id, key, request_hash)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise
    return claimed


# decides what an already used key means for this request
def check_existing_idempotency_key(
    db: Session, tenant_id: UUID, key: str, request_hash: str
) -> IdempotencyKey:
    settings = get_settings()
    existing = find_idempotency_key(db, tenant_id, key)
    if existing is None:
        raise IdempotencyInProgress(f"Idempotency key {key} is being released; retry shortly")

    now = datetime.now(timezone.utc)
    if existing.created_at < now - timedelta(hours=settings.app_idempotency_key_ttl_hours):
        reset = reset_expired_idempotency_key(db, existing.id, existing.lock_token, request_hash)
        if reset is None:
            raise IdempotencyInProgress(f"Idempotency key {key} is being used by another request")
        return reset

    if existing.request_hash != request_hash:
        raise IdempotencyMismatch(
            f"Idempotency key {key} was already used with a different request"
        )

    if existing.status == IdempotencyKeyStatus.DONE:
        return existing

    lock_timeout = timedelta(seconds=settings.app_idempotency_lock_timeout_seconds)
    if existing.locked_at > now - lock_timeout:
        raise IdempotencyInProgress(f"A request with idempotency key {key} is still in progress")

    taken_over = take_over_idempotency_key(db, existing.id, existing.lock_token)
    if taken_over is None:
        raise IdempotencyInProgress(f"Idempotency key {key} is being used by another request")
    return taken_over


# saves the response in the caller's transaction; raises if another request took the key over
def finish_idempotency_key(
    db: Session,
    claimed_key: IdempotencyKey,
    response_status: int,
    response_body: dict[str, Any],
) -> None:
    if not complete_idempotency_key(
        db, claimed_key.id, claimed_key.lock_token, response_status, response_body
    ):
        raise IdempotencyInProgress(
            f"Idempotency key {claimed_key.key} was taken over by another request"
        )


# frees the key after a failed request so the client can retry with the same key
def release_idempotency_key(db: Session, claimed_key: IdempotencyKey) -> None:
    try:
        db.rollback()
        delete_idempotency_key(db, claimed_key.id, claimed_key.lock_token)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
