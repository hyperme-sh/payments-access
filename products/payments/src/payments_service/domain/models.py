"""Intent / receipt request/response. JSON names match the integrator contract."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Asset = Literal["USDC"]
IntentStatus = Literal["quoted", "unavailable", "error"]
ReceiptStatus = Literal["verified", "not_found", "unverified", "expired", "error"]


class IntentRequest(BaseModel):
    """POST /api/v1/payments/v0/intent body."""

    model_config = ConfigDict(populate_by_name=True)

    resource: str = Field(..., min_length=1, max_length=256)
    asset: Asset = "USDC"
    amount: str | None = Field(default=None, max_length=32)
    client_hint: str | None = Field(
        default=None,
        max_length=128,
        validation_alias="clientHint",
        serialization_alias="clientHint",
    )


class IntentResponse(BaseModel):
    """Quote + pay-to. Fail-soft uses HTTP 200 + ok=false."""

    model_config = ConfigDict(populate_by_name=True)

    ok: bool
    status: IntentStatus
    intent_id: str | None = Field(
        default=None,
        validation_alias="intentId",
        serialization_alias="intentId",
    )
    resource: str
    asset: Asset
    amount: str | None = None
    pay_to: str | None = Field(
        default=None,
        validation_alias="payTo",
        serialization_alias="payTo",
    )
    memo: str | None = None
    expires_at: datetime | None = Field(
        default=None,
        validation_alias="expiresAt",
        serialization_alias="expiresAt",
    )
    upstream: str


class ReceiptRequest(BaseModel):
    """POST /api/v1/payments/v0/receipt body."""

    model_config = ConfigDict(populate_by_name=True)

    resource: str = Field(..., min_length=1, max_length=256)
    tx_ref: str = Field(
        ...,
        min_length=1,
        max_length=256,
        validation_alias="txRef",
        serialization_alias="txRef",
    )
    intent_id: str | None = Field(
        default=None,
        max_length=128,
        validation_alias="intentId",
        serialization_alias="intentId",
    )
    asset: Asset = "USDC"
    amount: str | None = Field(default=None, max_length=32)
    client_hint: str | None = Field(
        default=None,
        max_length=128,
        validation_alias="clientHint",
        serialization_alias="clientHint",
    )


class ReceiptResponse(BaseModel):
    """Receipt verify + optional access-until. Not a SociACL grant."""

    model_config = ConfigDict(populate_by_name=True)

    ok: bool
    status: ReceiptStatus
    resource: str
    access_until: datetime | None = Field(
        default=None,
        validation_alias="accessUntil",
        serialization_alias="accessUntil",
    )
    upstream: str
