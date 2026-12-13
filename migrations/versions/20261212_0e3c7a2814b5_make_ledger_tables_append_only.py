"""make ledger tables append only

Revision ID: 0e3c7a2814b5
Revises: 12d27cde5adf
Create Date: 2026-12-12 16:20:19.092711
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0e3c7a2814b5"
down_revision: str | Sequence[str] | None = "12d27cde5adf"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

LEDGER_TABLES = ["journal_entries", "postings"]


# Alembic has no trigger commands, so the functions and triggers are plain SQL
def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION ledger_reject_changes() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION
                '% on % is not allowed: ledger rows are append-only, post a reversal instead',
                TG_OP, TG_TABLE_NAME
                USING ERRCODE = 'check_violation';
        END;
        $$
        """
    )
    for table in LEDGER_TABLES:
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_append_only
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION ledger_reject_changes()
            """
        )
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_no_truncate
            BEFORE TRUNCATE ON {table}
            FOR EACH STATEMENT EXECUTE FUNCTION ledger_reject_changes()
            """
        )
    op.execute(
        """
        CREATE FUNCTION check_journal_entry_has_postings() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF (SELECT count(*) FROM postings WHERE entry_id = NEW.id) < 2 THEN
                RAISE EXCEPTION 'journal entry % needs at least 2 postings', NEW.id
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NULL;
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER trg_journal_entries_has_postings
        AFTER INSERT ON journal_entries
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION check_journal_entry_has_postings()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER trg_journal_entries_has_postings ON journal_entries")
    op.execute("DROP FUNCTION check_journal_entry_has_postings()")
    for table in LEDGER_TABLES:
        op.execute(f"DROP TRIGGER trg_{table}_no_truncate ON {table}")
        op.execute(f"DROP TRIGGER trg_{table}_append_only ON {table}")
    op.execute("DROP FUNCTION ledger_reject_changes()")
