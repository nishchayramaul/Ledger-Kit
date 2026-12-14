from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_tenant_id
from app.api.idempotency import IdempotencyKeyHeader, replay_saved_response
from app.db.session import get_db
from app.models.enums import IdempotencyKeyStatus
from app.models.transfer import Transfer
from app.schemas.transfer import TransferCreate, TransferResponse
from app.services.idempotency_service import (
    claim_idempotency_key,
    hash_request,
    release_idempotency_key,
)
from app.services.transfers_service import create_transfer, get_transfer

router = APIRouter(prefix="/api/v1/transfers", tags=["transfers"])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=TransferResponse)
def post_transfer(
    transfer: TransferCreate,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
    idempotency_key: IdempotencyKeyHeader = None,
) -> Transfer | JSONResponse:
    if idempotency_key is None:
        return create_transfer(db, tenant_id, transfer)

    request_hash = hash_request(request.method, transfer, request.url.path)
    claimed_key = claim_idempotency_key(db, tenant_id, idempotency_key, request_hash)
    if claimed_key.status == IdempotencyKeyStatus.DONE:
        return replay_saved_response(claimed_key)
    try:
        return create_transfer(db, tenant_id, transfer, claimed_key)
    except Exception:
        release_idempotency_key(db, claimed_key)
        raise


@router.get("/{transfer_id}", response_model=TransferResponse)
def get_transfer_by_id(
    transfer_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
) -> Transfer:
    return get_transfer(db, tenant_id, transfer_id)
