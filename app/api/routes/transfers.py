from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_tenant_id
from app.db.session import get_db
from app.models.transfer import Transfer
from app.schemas.transfer import TransferCreate, TransferResponse
from app.services.transfers_service import create_transfer, get_transfer

router = APIRouter(prefix="/api/v1/transfers", tags=["transfers"])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=TransferResponse)
def post_transfer(
    transfer: TransferCreate,
    db: Annotated[Session, Depends(get_db)],
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
) -> Transfer:
    return create_transfer(db, tenant_id, transfer)


@router.get("/{transfer_id}", response_model=TransferResponse)
def get_transfer_by_id(
    transfer_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
) -> Transfer:
    return get_transfer(db, tenant_id, transfer_id)
