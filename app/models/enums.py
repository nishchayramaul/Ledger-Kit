from enum import Enum


class AccountType(str, Enum):
    ASSET = "asset"
    LIABILITY = "liability"
    EQUITY = "equity"
    INCOME = "income"
    EXPENSE = "expense"


class NormalBalance(str, Enum):
    DEBIT = "debit"
    CREDIT = "credit"


class OverdraftPolicy(str, Enum):
    DISALLOW = "disallow"
    ALLOW = "allow"
    LIMIT = "limit"


class TransferMode(str, Enum):
    IMMEDIATE = "immediate"
    HOLD = "hold"


class TransferStatus(str, Enum):
    POSTED = "posted"
    HELD = "held"
    CAPTURED = "captured"
    VOIDED = "voided"
    EXPIRED = "expired"


class IdempotencyKeyStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    DONE = "done"
