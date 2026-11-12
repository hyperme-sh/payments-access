"""Intent / receipt request/response. JSON names match the integrator contract."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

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


class AccessQuantity(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    amount: int = Field(gt=0, le=2**63-1)
    unit: str = Field(pattern=r'^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}$')


class AccessRequest(BaseModel):
    """A scoped accounting reference, not client-asserted authorization."""
    model_config = ConfigDict(extra='forbid')
    resource: str = Field(pattern=r'^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}$')
    reference: str = Field(pattern=r'^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}$')
    quantity: AccessQuantity | None = None
    asset: Literal['USDC'] | None = None
    amount: str | None = Field(default=None, max_length=32)

    @model_validator(mode='after')
    def normalize_quantity(self):
        if self.quantity is not None:
            if self.asset is not None or self.amount is not None:
                raise ValueError('quantity and legacy asset/amount are mutually exclusive')
        elif self.asset is not None and self.amount is not None:
            from payments_service.accounting import legacy_quantity
            result = legacy_quantity(self.asset, self.amount)
            self.quantity = AccessQuantity(amount=result.amount, unit=result.unit)
        else:
            raise ValueError('quantity or explicit legacy asset/amount required')
        return self


class AccessResponse(BaseModel):
    allowed: bool
    resource: str
    reference: str
    expires_at: int
