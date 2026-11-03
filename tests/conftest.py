from __future__ import annotations

import uuid

import pytest

from api.core import config as api_config
from api.infrastructure.security import keycloak_jwt as kc_jwt

from payments_service.settings import load_payments_settings
from payments_service.upstream import MockPaymentsUpstream, MockTransfer

# Keep in sync with tests/test_payments_service.py. Do not `from tests.conftest import …` —
# after `uv sync --all-packages` that name resolves to another workspace
# member's tests/ (CI: core/acl-service) and collection fails.
TEST_RESOURCE = "content:essay:welcome"
TEST_TX_REF = "0xreceiptstub"
TEST_AMOUNT = "1.00"
TEST_UNAVAILABLE = "content:held:lab"
TEST_EXPIRED_TX = "0xexpiredstub"
TEST_MISMATCH_TX = "0xmismatchstub"


@pytest.fixture(autouse=True)
def _clear_keycloak_validator_cache() -> None:
    kc_jwt._validator_singleton.cache_clear()
    yield
    kc_jwt._validator_singleton.cache_clear()


@pytest.fixture(autouse=True)
def _payments_env(monkeypatch):
    monkeypatch.setenv("PAYMENTS_UPSTREAM", "mock")
    monkeypatch.setenv("PAYMENTS_PAY_TO", "0x1111111111111111111111111111111111111111")
    monkeypatch.setenv("PAYMENTS_ACCESS_TTL_SEC", "3600")
    monkeypatch.setenv("PAYMENTS_QUOTE_TTL_SEC", "900")
    monkeypatch.setattr(
        api_config.settings,
        "api_key_exchange_jwt_secret",
        "test-api-key-exchange-secret-min-32-chars!!",
    )


@pytest.fixture
def event_sink() -> list:
    return []


@pytest.fixture
def payments_upstream() -> MockPaymentsUpstream:
    return MockPaymentsUpstream(
        settings=load_payments_settings(),
        transfers={
            TEST_TX_REF: MockTransfer(resource=TEST_RESOURCE, amount=TEST_AMOUNT),
            TEST_EXPIRED_TX: MockTransfer(resource=TEST_RESOURCE, expired=True),
            TEST_MISMATCH_TX: MockTransfer(resource="content:other:item", amount="2.00"),
        },
        unavailable={TEST_UNAVAILABLE},
    )


@pytest.fixture
def app(event_sink, payments_upstream, monkeypatch):
    monkeypatch.setattr(
        api_config.settings,
        "database_url",
        "postgresql+asyncpg://x:x@localhost:1/x",
    )
    monkeypatch.setattr(api_config.settings, "service_name", "payments-service-test")

    from payments_service.app import create_app

    return create_app(
        test_event_sink=event_sink,
        enable_db_middleware=False,
        payments_upstream=payments_upstream,
    )


@pytest.fixture
async def http_client(app):
    import httpx
    from asgi_lifespan import LifespanManager

    async with LifespanManager(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client


@pytest.fixture
def tenant_a() -> uuid.UUID:
    return uuid.UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")


@pytest.fixture
def tenant_headers(tenant_a: uuid.UUID) -> dict[str, str]:
    from controlplane_identity.security.api_key_exchange_jwt import mint_api_key_session_jwt
    token = mint_api_key_session_jwt(key_record_id=tenant_a, tenant_id=tenant_a,
                                     scopes=["payments:access"], purpose="service")
    return {"X-Tenant-ID": str(tenant_a), "Authorization": f"Bearer {token}"}
