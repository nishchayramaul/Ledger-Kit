from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.models.enums import TransferMode, TransferStatus
from app.schemas.journal_entry import Description, ExternalRef
from app.schemas.money import CurrencyCode, MinorUnits, PositiveMinorUnits


class TransferCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    from_account_id: UUID
    to_account_id: UUID
    amount: PositiveMinorUnits
    currency: CurrencyCode
    description: Description
    external_ref: ExternalRef | None = None
    # defaults to the time the transfer is posted
    effective_at: AwareDatetime | None = None
    # 'hold' and hold_expires_in arrive with LK-28 (Sprint 5)
    mode: Literal[TransferMode.IMMEDIATE] = TransferMode.IMMEDIATE

    @model_validator(mode="after")
    def check_accounts_are_different(self) -> "TransferCreate":
        if self.from_account_id == self.to_account_id:
            raise ValueError("from_account_id and to_account_id must be different accounts")
        return self


class TransferResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    from_account_id: UUID
    to_account_id: UUID
    amount: MinorUnits = Field(validation_alias="amount_minor")
    currency: str
    description: str
    external_ref: str | None
    mode: TransferMode
    status: TransferStatus
    entry_id: UUID | None
    expires_at: AwareDatetime | None
    created_at: AwareDatetime
