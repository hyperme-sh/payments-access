"""POST /api/v1/payments/v0/intent and /receipt — paid access hops.

Not ``core/payment-service``. Receipt verify is
the required plane hop; intent is optional / client-side-capable.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request, status

from payments_service.auth import require_service_grant
from payments_service.domain.grants import AccessGrantRecord, AccessGrantStore
from payments_service.domain.models import (
    IntentRequest,
    IntentResponse,
    ReceiptRequest,
    ReceiptResponse,
)
from payments_service.settings import (
    PaymentsConfigError,
    PaymentsInputError,
    load_payments_settings,
    sanitize_amount,
    sanitize_resource,
    sanitize_tx_ref,
)
from payments_service.tenant import require_tenant_id
from payments_service.upstream import PaymentsUpstream, default_upstream

router = APIRouter(prefix="/payments", tags=["payments"])

_PAYMENTS_SECURITY = [{"BearerAuth": []}]


def _upstream(request: Request) -> PaymentsUpstream:
    existing = getattr(request.app.state, "payments_upstream", None)
    if existing is not None:
        return existing
    try:
        cfg = load_payments_settings()
    except PaymentsConfigError as exc:
        raise HTTPException(status_code=503, detail=exc.reason) from exc
    built = default_upstream(cfg)
    request.app.state.payments_upstream = built
    return built


def _grant_store(request: Request) -> AccessGrantStore:
    existing = getattr(request.app.state, "access_grants", None)
    if existing is not None:
        return existing
    store = AccessGrantStore()
    request.app.state.access_grants = store
    return store


def _load_settings_or_503():
    try:
        return load_payments_settings()
    except PaymentsConfigError as exc:
        raise HTTPException(status_code=503, detail=exc.reason) from exc


@router.post(
    "/v0/intent",
    response_model=IntentResponse,
    response_model_by_alias=True,
    status_code=status.HTTP_200_OK,
    openapi_extra={"security": _PAYMENTS_SECURITY},
    summary="Quote a USDC pay-to for paid access",
    description=(
        "Returns a mockable quote (pay-to + memo). Optional hop — a client "
        "that already knows the pay-to can skip this and POST /receipt. "
        "Verified tenant-bound purpose=service exchange JWT. Not Stripe. "
        "Does not write Gun or mint SociACL."
    ),
)
async def create_intent(request: Request, body: IntentRequest) -> IntentResponse:
    require_tenant_id(request)
    require_service_grant(request)
    try:
        resource = sanitize_resource(body.resource)
        amount = sanitize_amount(body.amount)
    except PaymentsInputError as exc:
        raise HTTPException(status_code=400, detail=exc.reason) from exc

    _load_settings_or_503()
    try:
        observation = await _upstream(request).quote(
            resource=resource,
            asset=body.asset,
            amount=amount,
        )
    except Exception:
        return IntentResponse(
            ok=False,
            status="error",
            resource=resource,
            asset=body.asset,
            upstream="error",
        )
    return IntentResponse(
        ok=observation.status == "quoted",
        status=observation.status,
        intent_id=observation.intent_id,
        resource=resource,
        asset=body.asset,
        amount=observation.amount,
        pay_to=observation.pay_to,
        memo=observation.memo,
        expires_at=observation.expires_at,
        upstream=observation.upstream,
    )


@router.post(
    "/v0/receipt",
    response_model=ReceiptResponse,
    response_model_by_alias=True,
    status_code=status.HTTP_200_OK,
    openapi_extra={"security": _PAYMENTS_SECURITY},
    summary="Verify a mock USDC transfer and record access",
    description=(
        "Verifies a mockable USDC transfer and, on success, records an "
        "in-memory accessUntil. This is an access grant *record*, not a "
        "SociACL see-grant. Verified tenant-bound purpose=service exchange "
        "JWT. Not Stripe / core/payment-service. Does not write Gun."
    ),
)
async def verify_receipt(request: Request, body: ReceiptRequest) -> ReceiptResponse:
    tenant_id = require_tenant_id(request)
    require_service_grant(request)
    try:
        resource = sanitize_resource(body.resource)
        tx_ref = sanitize_tx_ref(body.tx_ref)
        amount = sanitize_amount(body.amount)
    except PaymentsInputError as exc:
        raise HTTPException(status_code=400, detail=exc.reason) from exc

    _load_settings_or_503()
    try:
        observation = await _upstream(request).verify(
            resource=resource,
            tx_ref=tx_ref,
            intent_id=body.intent_id,
            asset=body.asset,
            amount=amount,
        )
    except Exception:
        return ReceiptResponse(
            ok=False,
            status="error",
            resource=resource,
            access_until=None,
            upstream="error",
        )
    if observation.status == "verified" and observation.access_until is not None:
        _grant_store(request).record(
            AccessGrantRecord(
                tenant_id=tenant_id,
                resource=resource,
                access_until=observation.access_until,
                tx_ref=tx_ref,
                verified_at=datetime.now(UTC),
            )
        )
    return ReceiptResponse(
        ok=observation.status == "verified",
        status=observation.status,
        resource=resource,
        access_until=observation.access_until,
        upstream=observation.upstream,
    )


from controlplane_accounting import AccountingError, Quantity, Scope
from payments_service.domain.models import AccessRequest, AccessResponse


@router.post('/v0/access', response_model=AccessResponse,
             openapi_extra={'security': _PAYMENTS_SECURITY})
async def check_access(request: Request, body: AccessRequest) -> AccessResponse:
    tenant = require_tenant_id(request)
    grant = require_service_grant(request)
    # No anonymous fallback subject is permitted for accounting references.
    if not grant.subject or grant.subject == 'service':
        raise HTTPException(status_code=401, detail='accounting subject required')
    accounting = getattr(request.app.state, 'access_accounting', None)
    if accounting is None:
        raise HTTPException(status_code=503, detail='accounting unavailable')
    try:
        result = await accounting.check(Scope(str(tenant), grant.subject), body.resource,
            body.reference, Quantity(body.quantity.amount, body.quantity.unit))
    except AccountingError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.code) from None
    except Exception:
        raise HTTPException(status_code=503, detail='accounting unavailable') from None
    return AccessResponse(allowed=True, resource=result.resource,
        reference=result.entitlement_id, expires_at=result.expires_at)
