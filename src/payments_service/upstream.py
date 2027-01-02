"""Mockable USDC quote / receipt protocol. Tests inject; CI never hits a chain.

Default is an in-memory catalog + transfer map. Observed transfer
payloads stay inside the protocol — callers only see status + quote
fields. No protocol token. No Fyber chip.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Literal, Protocol

from payments_service.settings import PaymentsInputError, PaymentsSettings, sanitize_amount

IntentStatus = Literal["quoted", "unavailable", "error"]
ReceiptStatus = Literal["verified", "not_found", "unverified", "expired", "error"]
DEFAULT_AMOUNT = "1.00"


@dataclass(frozen=True)
class QuoteObservation:
    status: IntentStatus
    intent_id: str | None
    amount: str | None
    pay_to: str | None
    memo: str | None
    expires_at: datetime | None
    upstream: str


@dataclass(frozen=True)
class ReceiptObservation:
    status: ReceiptStatus
    access_until: datetime | None
    upstream: str


@dataclass(frozen=True)
class MockTransfer:
    """A known mock USDC transfer. No private key. No live RPC."""

    resource: str
    asset: str = "USDC"
    amount: str = DEFAULT_AMOUNT
    expired: bool = False


class PaymentsUpstream(Protocol):
    async def quote(
        self,
        *,
        resource: str,
        asset: str,
        amount: str | None,
    ) -> QuoteObservation:
        raise NotImplementedError

    async def verify(
        self,
        *,
        resource: str,
        tx_ref: str,
        intent_id: str | None,
        asset: str,
        amount: str | None,
    ) -> ReceiptObservation:
        raise NotImplementedError


def _amounts_match(expected: str, supplied: str) -> bool:
    try:
        left = sanitize_amount(expected)
        right = sanitize_amount(supplied)
    except PaymentsInputError:
        return False
    return left is not None and right is not None and Decimal(left) == Decimal(right)


@dataclass
class MockPaymentsUpstream:
    """In-memory quotes and USDC transfers. Seed in tests or leave empty."""

    settings: PaymentsSettings
    transfers: dict[str, MockTransfer] = field(default_factory=dict)
    unavailable: set[str] = field(default_factory=set)
    name: str = "mock"

    async def quote(
        self,
        *,
        resource: str,
        asset: str,
        amount: str | None,
    ) -> QuoteObservation:
        if resource in self.unavailable:
            return QuoteObservation(
                status="unavailable",
                intent_id=None,
                amount=None,
                pay_to=None,
                memo=None,
                expires_at=None,
                upstream=self.name,
            )
        if asset != "USDC":
            return QuoteObservation(
                status="unavailable",
                intent_id=None,
                amount=None,
                pay_to=None,
                memo=None,
                expires_at=None,
                upstream=self.name,
            )
        intent_id = f"pay_{uuid.uuid4().hex}"
        quoted = amount or DEFAULT_AMOUNT
        expires = datetime.now(UTC) + timedelta(seconds=self.settings.quote_ttl_sec)
        return QuoteObservation(
            status="quoted",
            intent_id=intent_id,
            amount=quoted,
            pay_to=self.settings.pay_to,
            memo=intent_id,
            expires_at=expires,
            upstream=self.name,
        )

    async def verify(
        self,
        *,
        resource: str,
        tx_ref: str,
        intent_id: str | None,
        asset: str,
        amount: str | None,
    ) -> ReceiptObservation:
        del intent_id  # optional client-side binding; mock matches on txRef + resource
        seen = self.transfers.get(tx_ref)
        if seen is None:
            return ReceiptObservation(status="not_found", access_until=None, upstream=self.name)
        if seen.expired:
            return ReceiptObservation(status="expired", access_until=None, upstream=self.name)
        if seen.resource != resource or seen.asset != asset:
            return ReceiptObservation(status="unverified", access_until=None, upstream=self.name)
        if amount is not None and not _amounts_match(seen.amount, amount):
            return ReceiptObservation(status="unverified", access_until=None, upstream=self.name)
        access_until = datetime.now(UTC) + timedelta(seconds=self.settings.access_ttl_sec)
        return ReceiptObservation(
            status="verified",
            access_until=access_until,
            upstream=self.name,
        )


def default_upstream(settings: PaymentsSettings) -> PaymentsUpstream:
    return MockPaymentsUpstream(settings=settings)
