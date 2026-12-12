"""check journal entry balance at commit

Revision ID: 12d27cde5adf
Revises: db99a7288774
Create Date: 2026-12-12 15:24:40.328487
"""

from collections.abc import Sequence

from alembic import op

revision: str = "12d27cde5adf"
down_revision: str | Sequence[str] | None = "db99a7288774"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Alembic has no trigger commands, so the function and trigger are plain SQL
def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION check_journal_entry_is_balanced() RETURNS trigger
        LANGUAGE plpgsql AS $$
        DECLARE
            imbalance record;
        BEGIN
            SELECT currency,
                   coalesce(sum(amount_minor) FILTER (WHERE direction = 'debit'), 0) AS debits,
                   coalesce(sum(amount_minor) FILTER (WHERE direction = 'credit'), 0) AS credits
            INTO imbalance
            FROM postings
            WHERE entry_id = NEW.entry_id
            GROUP BY currency
            HAVING coalesce(sum(amount_minor) FILTER (WHERE direction = 'debit'), 0)
                <> coalesce(sum(amount_minor) FILTER (WHERE direction = 'credit'), 0)
            LIMIT 1;

            IF FOUND THEN
                RAISE EXCEPTION
                    'journal entry % is not balanced in %: debits %, credits %',
                    NEW.entry_id, imbalance.currency, imbalance.debits, imbalance.credits
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NULL;
        END;
        $$
        """
    )
    op.execute(
        """
        CREATE CONSTRAINT TRIGGER trg_postings_entry_is_balanced
        AFTER INSERT OR UPDATE ON postings
        DEFERRABLE INITIALLY DEFERRED
        FOR EACH ROW EXECUTE FUNCTION check_journal_entry_is_balanced()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER trg_postings_entry_is_balanced ON postings")
    op.execute("DROP FUNCTION check_journal_entry_is_balanced()")
