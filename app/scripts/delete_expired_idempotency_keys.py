from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.repositories.idempotency_key_repository import delete_expired_idempotency_keys


def main() -> None:
    ttl_hours = get_settings().app_idempotency_key_ttl_hours
    with SessionLocal() as db:
        try:
            deleted = delete_expired_idempotency_keys(db, ttl_hours)
            db.commit()
        except SQLAlchemyError:
            db.rollback()
            raise
    print(f"Deleted {deleted} idempotency keys older than {ttl_hours} hours")


if __name__ == "__main__":
    main()
