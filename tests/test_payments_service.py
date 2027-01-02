from __future__ import annotations

import pytest

from payments_service.auth import PAYMENTS_AUTH_REQUIRED, PAYMENTS_PURPOSE_REQUIRED
from payments_service.settings import (
    PaymentsConfigError,
    PaymentsInputError,
    load_payments_settings,
    sanitize_amount,
    sanitize_resource,
    sanitize_tx_ref,
)

# Keep in sync with tests/conftest.py. Do not `from tests.conftest import …` —
# after `uv sync --all-packages` that name resolves to another workspace
# member's tests/ (CI: core/acl-service) and collection fails.
_RESOURCE = "content:essay:welcome"
_TX_REF = "0xreceiptstub"
_AMOUNT = "1.00"
_UNAVAILABLE = "content:held:lab"
_EXPIRED_TX = "0xexpiredstub"
_MISMATCH_TX = "0xmismatchstub"
_PAY_TO = "0x1111111111111111111111111111111111111111"


def test_sanitize_resource_ok():
    assert sanitize_resource(_RESOURCE) == _RESOURCE


def test_sanitize_resource_rejects_url_and_spaces():
    with pytest.raises(PaymentsInputError):
        sanitize_resource("https://pay.example/content")
    with pytest.raises(PaymentsInputError):
        sanitize_resource("content essay")
    with pytest.raises(PaymentsInputError):
        sanitize_resource("")


def test_sanitize_tx_ref_and_amount():
    assert sanitize_tx_ref(_TX_REF) == _TX_REF
    assert sanitize_amount(_AMOUNT) == _AMOUNT
    assert sanitize_amount(None) is None
    with pytest.raises(PaymentsInputError):
        sanitize_tx_ref("https://etherscan.io/tx/0x1")
    with pytest.raises(PaymentsInputError):
        sanitize_amount("0")
    with pytest.raises(PaymentsInputError):
        sanitize_amount("-1.00")


@pytest.mark.asyncio
async def test_mock_upstream_amount_mismatch_and_non_usdc():
    from payments_service.upstream import MockPaymentsUpstream, MockTransfer

    upstream = MockPaymentsUpstream(
        settings=load_payments_settings(),
        transfers={_TX_REF: MockTransfer(resource=_RESOURCE, amount=_AMOUNT)},
    )
    mismatch = await upstream.verify(
        resource=_RESOURCE,
        tx_ref=_TX_REF,
        intent_id=None,
        asset="USDC",
        amount="9.99",
    )
    assert mismatch.status == "unverified"
    held = await upstream.quote(resource=_RESOURCE, asset="USDC", amount=None)
    assert held.status == "quoted"
    # Asset is schema-locked to USDC at the HTTP layer; protocol still fail-softs.
    bad_asset = await upstream.quote(resource=_RESOURCE, asset="FYBER", amount=_AMOUNT)
    assert bad_asset.status == "unavailable"


def test_load_settings_rejects_unknown_mode(monkeypatch):
    monkeypatch.setenv("PAYMENTS_UPSTREAM", "chain-rpc")
    with pytest.raises(PaymentsConfigError):
        load_payments_settings()


@pytest.mark.asyncio
async def test_health(http_client):
    r = await http_client.get("/api/v1/health/")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "Ok"


@pytest.mark.asyncio
async def test_intent_happy_path(http_client, tenant_headers, event_sink):
    r = await http_client.post(
        "/api/v1/payments/v0/intent",
        headers=tenant_headers,
        json={
            "resource": _RESOURCE,
            "asset": "USDC",
            "amount": _AMOUNT,
            "clientHint": "s3rch-next",
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] is True
    assert body["status"] == "quoted"
    assert body["resource"] == _RESOURCE
    assert body["asset"] == "USDC"
    assert body["amount"] == _AMOUNT
    assert body["payTo"] == _PAY_TO
    assert body["intentId"]
    assert body["memo"] == body["intentId"]
    assert "expiresAt" in body
    assert body["upstream"] == "mock"
    assert event_sink == []


@pytest.mark.asyncio
async def test_intent_unavailable_fail_soft(http_client, tenant_headers):
    r = await http_client.post(
        "/api/v1/payments/v0/intent",
        headers=tenant_headers,
        json={"resource": _UNAVAILABLE, "asset": "USDC"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] is False
    assert body["status"] == "unavailable"
    assert body["payTo"] is None
    assert body["intentId"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize("amount", ["1", "1.0", _AMOUNT, "1.000000"])
async def test_receipt_happy_path_records_access(
    http_client, tenant_headers, event_sink, app, tenant_a, amount
):
    r = await http_client.post(
        "/api/v1/payments/v0/receipt",
        headers=tenant_headers,
        json={
            "resource": _RESOURCE,
            "txRef": _TX_REF,
            "asset": "USDC",
            "amount": amount,
            "clientHint": "s3rch-next",
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] is True
    assert body["status"] == "verified"
    assert body["resource"] == _RESOURCE
    assert body["accessUntil"]
    assert body["upstream"] == "mock"
    assert event_sink == []
    grant = app.state.access_grants.get(tenant_a, _RESOURCE)
    assert grant is not None
    assert grant.tx_ref == _TX_REF


@pytest.mark.asyncio
@pytest.mark.parametrize("amount", ["0.999999", "1.000001"])
async def test_receipt_one_micro_usdc_difference_denies_access(
    http_client, tenant_headers, app, tenant_a, amount
):
    response = await http_client.post(
        "/api/v1/payments/v0/receipt",
        headers=tenant_headers,
        json={"resource": _RESOURCE, "txRef": _TX_REF, "amount": amount},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "unverified"
    assert response.json()["accessUntil"] is None
    assert app.state.access_grants.get(tenant_a, _RESOURCE) is None


@pytest.mark.asyncio
@pytest.mark.parametrize("seed", ["", "NaN", "1e0", "1.0000000"])
async def test_invalid_mock_amount_cannot_match(seed):
    from payments_service.upstream import MockPaymentsUpstream, MockTransfer

    upstream = MockPaymentsUpstream(
        settings=load_payments_settings(),
        transfers={_TX_REF: MockTransfer(resource=_RESOURCE, amount=seed)},
    )
    result = await upstream.verify(
        resource=_RESOURCE, tx_ref=_TX_REF, intent_id=None, asset="USDC", amount="1"
    )
    assert result.status == "unverified"
    assert result.access_until is None


@pytest.mark.asyncio
async def test_receipt_unknown_tx_not_found(http_client, tenant_headers):
    r = await http_client.post(
        "/api/v1/payments/v0/receipt",
        headers=tenant_headers,
        json={"resource": _RESOURCE, "txRef": "0xmissing"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] is False
    assert body["status"] == "not_found"
    assert body["accessUntil"] is None


@pytest.mark.asyncio
async def test_receipt_mismatch_unverified(http_client, tenant_headers):
    r = await http_client.post(
        "/api/v1/payments/v0/receipt",
        headers=tenant_headers,
        json={"resource": _RESOURCE, "txRef": _MISMATCH_TX, "amount": _AMOUNT},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] is False
    assert body["status"] == "unverified"
    assert body["accessUntil"] is None


@pytest.mark.asyncio
async def test_receipt_expired_fail_soft(http_client, tenant_headers):
    r = await http_client.post(
        "/api/v1/payments/v0/receipt",
        headers=tenant_headers,
        json={"resource": _RESOURCE, "txRef": _EXPIRED_TX},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] is False
    assert body["status"] == "expired"
    assert body["accessUntil"] is None


@pytest.mark.asyncio
async def test_receipt_upstream_error_fail_soft(event_sink, monkeypatch, tenant_headers):
    from api.core import config as api_config
    from payments_service.app import create_app
    from payments_service.settings import load_payments_settings
    from payments_service.upstream import MockPaymentsUpstream

    class _Boom(MockPaymentsUpstream):
        async def verify(self, **kwargs):
            raise RuntimeError("no live rpc")

    monkeypatch.setattr(
        api_config.settings,
        "database_url",
        "postgresql+asyncpg://x:x@localhost:1/x",
    )
    monkeypatch.setattr(api_config.settings, "service_name", "payments-service-test")
    app = create_app(
        test_event_sink=event_sink,
        enable_db_middleware=False,
        payments_upstream=_Boom(settings=load_payments_settings()),
    )

    import httpx
    from asgi_lifespan import LifespanManager

    async with LifespanManager(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            r = await client.post(
                "/api/v1/payments/v0/receipt",
                headers=tenant_headers,
                json={"resource": _RESOURCE, "txRef": _TX_REF},
            )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["ok"] is False
    assert body["status"] == "error"
    assert event_sink == []


@pytest.mark.asyncio
async def test_default_mock_upstream_without_injection(event_sink, monkeypatch, tenant_headers):
    from api.core import config as api_config
    from payments_service.app import create_app

    monkeypatch.setattr(
        api_config.settings,
        "database_url",
        "postgresql+asyncpg://x:x@localhost:1/x",
    )
    monkeypatch.setattr(api_config.settings, "service_name", "payments-service-test")
    app = create_app(test_event_sink=event_sink, enable_db_middleware=False)

    import httpx
    from asgi_lifespan import LifespanManager

    async with LifespanManager(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            quoted = await client.post(
                "/api/v1/payments/v0/intent",
                headers=tenant_headers,
                json={"resource": _RESOURCE, "asset": "USDC"},
            )
            missing = await client.post(
                "/api/v1/payments/v0/receipt",
                headers=tenant_headers,
                json={"resource": _RESOURCE, "txRef": _TX_REF},
            )
    assert quoted.status_code == 200, quoted.text
    assert quoted.json()["ok"] is True
    assert quoted.json()["status"] == "quoted"
    assert missing.status_code == 200, missing.text
    assert missing.json()["ok"] is False
    assert missing.json()["status"] == "not_found"
    assert event_sink == []


@pytest.mark.asyncio
async def test_bearer_api_key(http_client, tenant_a):
    r = await http_client.post(
        "/api/v1/payments/v0/receipt",
        headers={
            "X-Tenant-ID": str(tenant_a),
            "Authorization": "Bearer pk_test.payments-service",
        },
        json={"resource": _RESOURCE, "txRef": _TX_REF},
    )
    assert r.status_code == 401, r.text


@pytest.mark.asyncio
async def test_unauth_401(http_client, tenant_a):
    r = await http_client.post(
        "/api/v1/payments/v0/receipt",
        headers={"X-Tenant-ID": str(tenant_a)},
        json={"resource": _RESOURCE, "txRef": _TX_REF},
    )
    assert r.status_code == 401
    assert r.json()["detail"] == PAYMENTS_AUTH_REQUIRED


@pytest.mark.asyncio
async def test_missing_tenant_400(http_client):
    r = await http_client.post(
        "/api/v1/payments/v0/receipt",
        headers={"X-Api-Key": "pk_test.payments-service"},
        json={"resource": _RESOURCE, "txRef": _TX_REF},
    )
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_bad_resource_400(http_client, tenant_headers):
    r = await http_client.post(
        "/api/v1/payments/v0/intent",
        headers=tenant_headers,
        json={"resource": "https://127.0.0.1/pay", "asset": "USDC"},
    )
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_service_exchange_jwt(http_client, tenant_a):
    from api.infrastructure.security.api_key_exchange_jwt import mint_api_key_session_jwt

    token = mint_api_key_session_jwt(
        key_record_id=tenant_a,
        tenant_id=tenant_a,
        scopes=["payments:receipt"],
        purpose="service",
    )
    r = await http_client.post(
        "/api/v1/payments/v0/receipt",
        headers={
            "X-Tenant-ID": str(tenant_a),
            "Authorization": f"Bearer {token}",
        },
        json={"resource": _RESOURCE, "txRef": _TX_REF},
    )
    assert r.status_code == 200, r.text
    assert r.json()["ok"] is True


@pytest.mark.asyncio
async def test_rejects_ir_and_renter_purpose(http_client, tenant_a):
    from api.infrastructure.security.api_key_exchange_jwt import mint_api_key_session_jwt

    for purpose in ("ir", "renter"):
        token = mint_api_key_session_jwt(
            key_record_id=tenant_a,
            tenant_id=tenant_a,
            scopes=["payments:receipt"],
            purpose=purpose,
        )
        r = await http_client.post(
            "/api/v1/payments/v0/receipt",
            headers={
                "X-Tenant-ID": str(tenant_a),
                "Authorization": f"Bearer {token}",
            },
            json={"resource": _RESOURCE, "txRef": _TX_REF},
        )
        assert r.status_code == 401, purpose
        assert r.json()["detail"] == PAYMENTS_PURPOSE_REQUIRED


@pytest.mark.asyncio
async def test_rejects_hypermesh_identities(http_client, tenant_a):
    for token in ("hm_gw_not-a-key", "hm_dev_not-a-key", "hm_site_not-a-key", "hm1.not-a-ticket"):
        r = await http_client.post(
            "/api/v1/payments/v0/receipt",
            headers={
                "X-Tenant-ID": str(tenant_a),
                "Authorization": f"Bearer {token}",
            },
            json={"resource": _RESOURCE, "txRef": _TX_REF},
        )
        assert r.status_code == 401, token


@pytest.mark.asyncio
async def test_bad_upstream_mode_fail_closed(http_client, tenant_headers, monkeypatch):
    monkeypatch.setenv("PAYMENTS_UPSTREAM", "rpc")
    r = await http_client.post(
        "/api/v1/payments/v0/receipt",
        headers=tenant_headers,
        json={"resource": _RESOURCE, "txRef": _TX_REF},
    )
    assert r.status_code == 503
    assert "PAYMENTS_UPSTREAM" in r.json()["detail"]


@pytest.mark.asyncio
async def test_openapi_includes_hops(http_client):
    r = await http_client.get("/openapi.json")
    assert r.status_code == 200
    spec = r.json()
    assert "/api/v1/health/" in spec["paths"]
    assert "/api/v1/payments/v0/intent" in spec["paths"]
    assert "/api/v1/payments/v0/receipt" in spec["paths"]
    schemas = spec["components"]["schemas"]
    assert "IntentRequest" in schemas
    assert "ReceiptRequest" in schemas
    assert "txRef" in schemas["ReceiptRequest"]["properties"]
    assert "accessUntil" in schemas["ReceiptResponse"]["properties"]
    assert "payTo" in schemas["IntentResponse"]["properties"]
    schemes = spec["components"]["securitySchemes"]
    assert "ApiKeyAuth" not in schemes
    assert schemes["BearerAuth"]["bearerFormat"] == "exchange JWT"
    assert "Stripe" not in spec["info"]["description"] or "NOT" in spec["info"]["description"]
    assert "No live fund transfer is supported" in spec["info"]["description"]
    assert "core/payment-service" not in spec["info"]["description"]
    assert spec["info"]["title"] == "Payments access"
