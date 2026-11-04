"""Verified, tenant-bound service exchange JWT gate for payments hops.

Raw API keys must be validated and exchanged by the credential owner first.
This service never infers authorization from a credential's shape.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from fastapi import HTTPException, Request

from payments_service.tenant import require_tenant_id

PAYMENTS_AUTH_REQUIRED = "product API key required"
PAYMENTS_PURPOSE_REQUIRED = "purpose service API key required"
PAYMENTS_PURPOSE_SERVICE = "service"
TENANT_CLAIM = "https://spanopticon.dev/tenant_id"

DEVICE_SECRET_HEAD = "hm_dev_"
GATEWAY_SECRET_HEAD = "hm_gw_"
SITE_TOKEN_HEAD = "hm_site_"
TICKET_PREFIX = "hm1."


class PaymentsUnauthorized(HTTPException):
    def __init__(self, detail: str = PAYMENTS_AUTH_REQUIRED) -> None:
        super().__init__(status_code=401, detail=detail)


@dataclass(frozen=True)
class ServiceGrant:
    kind: Literal["exchange_jwt"]
    subject: str
    purpose: str


def looks_like_jwt(token: str) -> bool:
    if token.startswith((GATEWAY_SECRET_HEAD, DEVICE_SECRET_HEAD, SITE_TOKEN_HEAD, TICKET_PREFIX)):
        return False
    parts = token.split(".")
    return len(parts) == 3 and all(parts)


def _bearer(request: Request) -> str | None:
    raw = request.headers.get("Authorization")
    if not raw:
        return None
    scheme, _, token = raw.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def _subject_from_jwt(claims: dict[str, Any]) -> str:
    raw = claims.get("sub")
    if raw:
        return str(raw)
    return "service"


def _tenant_matches(claims: dict[str, Any], tenant_id: str) -> bool:
    # Require the issuer's canonical tenant claim; reject conflicting aliases.
    return (
        claims.get(TENANT_CLAIM) == tenant_id
        and ("tenant_id" not in claims or claims["tenant_id"] == tenant_id)
    )


def _exchange_jwt_claims(token: str) -> dict[str, Any] | None:
    """Local decode of the gateway-minted API-key session JWT. Not Keycloak."""

    try:
        from controlplane_identity.security.api_key_exchange_jwt import (
            try_decode_api_key_session_jwt,
        )
    except Exception:
        return None
    return try_decode_api_key_session_jwt(token)


def require_service_grant(request: Request) -> ServiceGrant:
    """Require a signed exchange credential with explicit service and tenant binding."""
    tenant_id = require_tenant_id(request)
    bearer = _bearer(request)
    if not bearer or not looks_like_jwt(bearer):
        raise PaymentsUnauthorized()
    claims = _exchange_jwt_claims(bearer)
    if claims is None or not _tenant_matches(claims, str(tenant_id)):
        raise PaymentsUnauthorized()
    if claims.get("purpose") != PAYMENTS_PURPOSE_SERVICE:
        raise PaymentsUnauthorized(PAYMENTS_PURPOSE_REQUIRED)
    return ServiceGrant(
        kind="exchange_jwt",
        subject=_subject_from_jwt(claims),
        purpose=PAYMENTS_PURPOSE_SERVICE,
    )
