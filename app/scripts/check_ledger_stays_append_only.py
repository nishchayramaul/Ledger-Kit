import ast
import re
import sys
from pathlib import Path

MIGRATIONS_PATH = Path("migrations/versions")
LEDGER_TABLES = r"(journal_entries|postings)"
FORBIDDEN_PATTERNS = {
    "grants UPDATE, DELETE or TRUNCATE on a ledger table": re.compile(
        rf"GRANT\s[^;]*\b(UPDATE|DELETE|TRUNCATE|ALL)\b[^;]*\bON\s+(TABLE\s+)?{LEDGER_TABLES}\b",
        re.IGNORECASE,
    ),
    "disables triggers on a ledger table": re.compile(
        rf"ALTER\s+TABLE\s+{LEDGER_TABLES}\s+DISABLE\s+TRIGGER", re.IGNORECASE
    ),
    "drops a ledger protection trigger": re.compile(
        rf"DROP\s+TRIGGER\s+(IF\s+EXISTS\s+)?trg_{LEDGER_TABLES}_", re.IGNORECASE
    ),
}


# returns the source of a migration's upgrade() function; downgrade() may undo protections
def read_upgrade_source(path: Path) -> str:
    source = path.read_text()
    for node in ast.parse(source, filename=str(path)).body:
        if isinstance(node, ast.FunctionDef) and node.name == "upgrade":
            return ast.get_source_segment(source, node) or ""
    return ""


def find_ledger_violations(path: Path) -> list[str]:
    upgrade_source = read_upgrade_source(path)
    return [
        f"{path}: upgrade() {problem}"
        for problem, pattern in FORBIDDEN_PATTERNS.items()
        if pattern.search(upgrade_source)
    ]


def main() -> int:
    violations = [
        violation
        for path in sorted(MIGRATIONS_PATH.glob("*.py"))
        for violation in find_ledger_violations(path)
    ]
    for violation in violations:
        print(violation)
    if violations:
        print("journal_entries and postings are append-only; fix mistakes with reversal entries.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
