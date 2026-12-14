from typing import Annotated, cast

from fastapi import Header
from fastapi.responses import JSONResponse

from app.models.idempotency_key import IdempotencyKey

REPLAYED_HEADER = "Idempotent-Replayed"

# optional Idempotency-Key header: 1 to 255 printable ASCII characters, no spaces
IdempotencyKeyHeader = Annotated[
    str | None, Header(min_length=1, max_length=255, pattern=r"^[\x21-\x7E]+$")
]


# sends back the response saved the first time this key was used
def replay_saved_response(saved_key: IdempotencyKey) -> JSONResponse:
    # ck_idempotency_keys_response_when_done guarantees a done key has both values
    return JSONResponse(
        saved_key.response_body,
        status_code=cast(int, saved_key.response_status),
        headers={REPLAYED_HEADER: "true"},
    )
