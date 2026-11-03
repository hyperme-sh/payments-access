"""Mock-first USDC rail. CI never needs live chain RPC.

This is not Hypermesh Phase 1 USDC lease payments and not
``core/payment-service``. Unknown upstream modes fail closed (503).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Literal

UPSTREAM_ENV = "PAYMENTS_UPSTREAM"
PAY_TO_ENV = "PAYMENTS_PAY_TO"
ACCESS_TTL_ENV = "PAYMENTS_ACCESS_TTL_SEC"
QUOTE_TTL_ENV = "PAYMENTS_QUOTE_TTL_SEC"
DEFAULT_UPSTREAM = "mock"
DEFAULT_PAY_TO = "0x1111111111111111111111111111111111111111"
DEFAULT_ACCESS_TTL_SEC = 3600
DEFAULT_QUOTE_TTL_SEC = 900
RESOURCE_MAX_LEN = 256
TX_REF_MAX_LEN = 256
AMOUNT_MAX_LEN = 32

_BAD_RESOURCE = "resource is invalid"
_BAD_TX = "txRef is invalid"
_BAD_AMOUNT = "amount is invalid"
_ALLOWED_RESOURCE = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789:._/-")
_ALLOWED_TX = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789:._/-")
_AMOUNT_RE = re.compile(r"^(?:0|[1-9]\d*)(?:\.\d{1,6})?$")


class PaymentsConfigError(Exception):
    """Misconfiguration. Hops map this to 503 fail-closed."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class PaymentsInputError(ValueError):
    """Caller-supplied field failed validation (400)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class PaymentsSettings:
    upstream: Literal["mock"]
    pay_to: str
    access_ttl_sec: int
    quote_ttl_sec: int


def _require_positive_int(name: str, raw: str | None, default: int) -> int:
    text = (raw or "").strip()
    if not text:
        return default
    try:
        value = int(text)
    except ValueError as exc:
        raise PaymentsConfigError(f"{name} must be an integer") from exc
    if value < 1:
        raise PaymentsConfigError(f"{name} must be >= 1")
    return value


def sanitize_resource(resource: str) -> str:
    """Content/connection identifier. Never credentials, never a fetch URL."""

    raw = (resource or "").strip()
    if not raw:
        raise PaymentsInputError("resource is required")
    if len(raw) > RESOURCE_MAX_LEN:
        raise PaymentsInputError("resource too long")
    if any(ch.isspace() for ch in raw) or "://" in raw:
        raise PaymentsInputError(_BAD_RESOURCE)
    if any(ch not in _ALLOWED_RESOURCE for ch in raw):
        raise PaymentsInputError(_BAD_RESOURCE)
    return raw


def sanitize_tx_ref(tx_ref: str) -> str:
    raw = (tx_ref or "").strip()
    if not raw:
        raise PaymentsInputError("txRef is required")
    if len(raw) > TX_REF_MAX_LEN:
        raise PaymentsInputError("txRef too long")
    if any(ch.isspace() for ch in raw) or "://" in raw:
        raise PaymentsInputError(_BAD_TX)
    if any(ch not in _ALLOWED_TX for ch in raw):
        raise PaymentsInputError(_BAD_TX)
    return raw


def sanitize_amount(amount: str | None) -> str | None:
    if amount is None:
        return None
    raw = amount.strip()
    if not raw:
        return None
    if len(raw) > AMOUNT_MAX_LEN or not _AMOUNT_RE.match(raw):
        raise PaymentsInputError(_BAD_AMOUNT)
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise PaymentsInputError(_BAD_AMOUNT) from exc
    if value <= 0:
        raise PaymentsInputError(_BAD_AMOUNT)
    return raw


def load_payments_settings() -> PaymentsSettings:
    raw = (os.environ.get(UPSTREAM_ENV) or DEFAULT_UPSTREAM).strip().lower()
    if raw != "mock":
        raise PaymentsConfigError("PAYMENTS_UPSTREAM must be mock")
    pay_to = (os.environ.get(PAY_TO_ENV) or DEFAULT_PAY_TO).strip()
    if not pay_to or any(ch.isspace() for ch in pay_to) or len(pay_to) > 128:
        raise PaymentsConfigError("PAYMENTS_PAY_TO is invalid")
    return PaymentsSettings(
        upstream="mock",
        pay_to=pay_to,
        access_ttl_sec=_require_positive_int(
            ACCESS_TTL_ENV, os.environ.get(ACCESS_TTL_ENV), DEFAULT_ACCESS_TTL_SEC
        ),
        quote_ttl_sec=_require_positive_int(
            QUOTE_TTL_ENV, os.environ.get(QUOTE_TTL_ENV), DEFAULT_QUOTE_TTL_SEC
        ),
    )
