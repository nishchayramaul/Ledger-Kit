from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import Row
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_tenant_id
from app.db.session import get_db
from app.models.account import Account
from app.models.enums import AccountType
from app.schemas.account import (
    AccountBalanceResponse,
    AccountCreate,
    AccountPage,
    AccountResponse,
    AccountUpdate,
)
from app.schemas.money import CurrencyCode
from app.services.account_service import (
    create_account,
    get_account,
    get_account_balance,
    search_accounts,
    update_account,
)

router = APIRouter(prefix="/api/v1/accounts", tags=["accounts"])

DEFAULT_PAGE_SIZE = 100
MAX_PAGE_SIZE = 100


@router.post("", status_code=status.HTTP_201_CREATED, response_model=AccountResponse)
def post_account(
    account: AccountCreate,
    db: Annotated[Session, Depends(get_db)],
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
) -> Account:
    return create_account(db, tenant_id, account)


@router.get("/{account_id}", response_model=AccountResponse)
def get_account_by_id(
    account_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
) -> Account:
    return get_account(db, tenant_id, account_id)


@router.patch("/{account_id}", response_model=AccountResponse)
def patch_account(
    account_id: UUID,
    update: AccountUpdate,
    db: Annotated[Session, Depends(get_db)],
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
) -> Account:
    return update_account(db, tenant_id, account_id, update)


@router.get("/{account_id}/balance", response_model=AccountBalanceResponse)
def get_balance_by_account_id(
    account_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
) -> Row[Any]:
    return get_account_balance(db, tenant_id, account_id)


@router.get("", response_model=AccountPage)
def get_accounts_by_criteria(
    db: Annotated[Session, Depends(get_db)],
    tenant_id: Annotated[UUID, Depends(get_current_tenant_id)],
    account_type: Annotated[AccountType | None, Query(alias="type")] = None,
    currency: CurrencyCode | None = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    cursor: str | None = None,
) -> dict[str, object]:
    accounts, next_cursor = search_accounts(db, tenant_id, account_type, currency, limit, cursor)
    return {"data": accounts, "next_cursor": next_cursor}
