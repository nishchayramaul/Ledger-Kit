from uuid import UUID

from sqlalchemy.orm import Session

from app.models import Tenant


def get_tenant(db: Session, tenant_id: UUID) -> Tenant | None:
    return db.query(Tenant).filter(Tenant.id == tenant_id, Tenant.status == "active").first()
