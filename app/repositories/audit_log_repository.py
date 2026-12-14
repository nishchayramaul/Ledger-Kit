from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def insert_audit_log(
    db: Session,
    tenant_id: UUID,
    actor: str,
    action: str,
    target_type: str,
    target_id: UUID,
    before: dict[str, Any],
    after: dict[str, Any],
) -> None:
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            actor=actor,
            action=action,
            target_type=target_type,
            target_id=target_id,
            before=before,
            after=after,
        )
    )
