import time
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from payments_service.sandbox import ISSUER, create_sandbox


async def test_synthetic_access(monkeypatch):
    tenant = str(uuid4())
    monkeypatch.setenv("S3RCH_SPANOPTICON_TENANT_ID", tenant)
    monkeypatch.setenv("S3RCH_ACCESS_ENV", "test-vm-synthetic")
    monkeypatch.setenv("KEYCLOAK_ISSUER", ISSUER)
    monkeypatch.delenv("PAYMENTS_UPSTREAM", raising=False)
    with pytest.raises(RuntimeError):
        create_sandbox()
    monkeypatch.setenv("PAYMENTS_UPSTREAM", "mock")
    key = "a"*64+"."+"b"*64
    claims = dict(iss=ISSUER, azp="s3rch-web", aud="s3rch-web", typ="Bearer", sub="fixture",
                  exp=int(time.time())+600, principal=key, currentKey=key,
                  scope="payments:sandbox:intent payments:sandbox:receipt")
    validator = AsyncMock()
    validator.validate.return_value = claims
    app = create_sandbox(validator=validator)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://fixture.invalid/api/v1/payments/v0/",
                           headers={"Authorization": "Bearer fixture", "X-Tenant-ID": tenant}) as client:
        assert (await client.post("intent", json={"resource": "not-a-fixture"})).status_code == 422
        data = {"resource": "fixture:"+str(uuid4())}
        assert (await client.post("intent", json=data, headers={"X-Tenant-ID":str(uuid4())})).status_code == 403
        data["intent"] = (await client.post("intent", json=data)).json()["intent"]
        claims["principal"] = key.upper()
        assert (await client.post("receipt", json=data)).status_code == 403
        claims["principal"] = key
        first = (await client.post("receipt", json=data)).json()
        assert first["sandbox"] is True and first["resource"] == data["resource"]
        assert (await client.post("receipt", json=data)).json() == first
        claims["scope"] = "payments:sandbox:intent"
        assert (await client.post("receipt", json=data)).status_code == 403


def test_standalone_factory_configures_identity(monkeypatch):
    from controlplane_identity import configuration
    monkeypatch.setattr(configuration, "_configured", None)
    monkeypatch.setenv("S3RCH_SPANOPTICON_TENANT_ID", str(uuid4()))
    monkeypatch.setenv("S3RCH_ACCESS_ENV", "test-vm-synthetic")
    monkeypatch.setenv("KEYCLOAK_ISSUER", ISSUER)
    monkeypatch.setenv("PAYMENTS_UPSTREAM", "mock")
    create_sandbox()
    assert configuration.settings.keycloak_allowed_audience_set() == {"s3rch-web"}
    assert configuration.settings.keycloak_allowed_azp_set() == {"s3rch-web"}
