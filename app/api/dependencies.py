from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.error import TenantNotConfigured
from app.db.session import get_db
from app.repositories.tenant import get_tenant


# returns the tenant for this request; one demo tenant from .env until API keys arrive in LK-18
def get_current_tenant_id(
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> UUID:
    tenant_id = settings.app_default_tenant_id
    if tenant_id is None:
        raise TenantNotConfigured(
            "Set APP_DEFAULT_TENANT_ID in .env; `make seed` prints the demo tenant id"
        )
    if get_tenant(db, tenant_id) is None:
        raise TenantNotConfigured(f"Tenant {tenant_id} not found or not active")
    return tenant_id
