from dataclasses import replace
from unittest.mock import AsyncMock

import pytest
from controlplane_accounting import AccountingError, Capabilities, Entitlement, Quantity, Scope
from payments_service.accounting import AccessAccounting, configured_access, legacy_quantity

SCOPE = Scope('tenant-a', 'subject-a')
RESOURCE = 'listing:one'


def backend():
    return AsyncMock(capabilities=AsyncMock(return_value=Capabilities(SCOPE, ('access',), ('entitlement',))),
                     entitlement=AsyncMock(return_value=Entitlement(SCOPE, 'purchase-1', RESOURCE, True, 200, Quantity(1,'access'))))


@pytest.mark.asyncio
async def test_replay_rechecks_revocation_and_never_mutates():
    owner = backend()
    client = AccessAccounting(owner, clock=lambda: 100)
    for _ in range(2):
        assert (await client.check(SCOPE, RESOURCE, 'purchase-1', Quantity(1,'access'))).allowed
    owner.entitlement.return_value = replace(owner.entitlement.return_value, allowed=False)
    with pytest.raises(AccountingError, match='forbidden'):
        await client.check(SCOPE, RESOURCE, 'purchase-1', Quantity(1,'access'))
    assert owner.entitlement.await_count == 3
    assert {call[0] for call in owner.mock_calls} == {'capabilities', 'entitlement'}


@pytest.mark.parametrize('change,code', [
    ({'scope': Scope('tenant-b','subject-a')},'not_found'),
    ({'scope': Scope('tenant-a','subject-b')},'not_found'),
    ({'resource':'listing:other'},'forbidden'),
    ({'entitlement_id':'forged'},'forbidden'),
    ({'expires_at':100},'expired'),
    ({'allowed':False},'forbidden'),
])
@pytest.mark.asyncio
async def test_untrusted_entitlement_refusals(change, code):
    owner = backend()
    owner.entitlement.return_value = replace(owner.entitlement.return_value, **change)
    with pytest.raises(AccountingError, match=code):
        await AccessAccounting(owner, clock=lambda:100).check(SCOPE, RESOURCE, 'purchase-1', Quantity(1,'access'))


@pytest.mark.asyncio
async def test_unknown_unit_never_calls_entitlement():
    owner = backend()
    with pytest.raises(AccountingError, match='unsupported'):
        await AccessAccounting(owner).check(SCOPE, RESOURCE, 'purchase-1', Quantity(1,'unknown'))
    owner.entitlement.assert_not_called()


def test_default_disabled_and_explicit_exact_legacy_mapping(monkeypatch):
    monkeypatch.delenv('PAYMENTS_ACCOUNTING_BACKEND', raising=False)
    assert configured_access() is None
    assert legacy_quantity('USDC','1.000001') == Quantity(1000001, 'micro-USDC')
    with pytest.raises(AccountingError): legacy_quantity('USD','1')


@pytest.mark.asyncio
async def test_http_scope_is_authenticated_and_outage_is_sanitized(http_client, app, tenant_headers):
    from controlplane_identity.security.api_key_exchange_jwt import try_decode_api_key_session_jwt
    token = tenant_headers['Authorization'].split()[1]
    claims = try_decode_api_key_session_jwt(token)
    scope = Scope(tenant_headers['X-Tenant-ID'], claims['sub'])
    owner = backend()
    owner.capabilities.return_value = Capabilities(scope, ('access',), ('entitlement',))
    owner.entitlement.return_value = Entitlement(scope,'purchase-1',RESOURCE,True,2**40,Quantity(1,'access'))
    app.state.access_accounting = AccessAccounting(owner)
    body = {'resource':RESOURCE,'reference':'purchase-1','quantity':{'amount':1,'unit':'access'}}
    response = await http_client.post('/api/v1/payments/v0/access',headers=tenant_headers,json=body)
    assert response.status_code == 200
    owner.entitlement.assert_awaited_once_with(scope, RESOURCE)
    owner.entitlement.side_effect = RuntimeError('private upstream token')
    response = await http_client.post('/api/v1/payments/v0/access',headers=tenant_headers,json=body)
    assert response.status_code == 503
    assert 'private' not in response.text
    response = await http_client.post('/api/v1/payments/v0/access',headers=tenant_headers,json={**body,'subject_id':'other'})
    assert response.status_code == 422


def test_access_wire_legacy_mapping_and_no_ambiguous_units():
    from pydantic import ValidationError
    from payments_service.domain.models import AccessRequest
    body = {'resource':RESOURCE,'reference':'purchase-1','asset':'USDC','amount':'1.000001'}
    assert AccessRequest(**body).quantity.unit == 'micro-USDC'
    assert AccessRequest(**body).quantity.amount == 1000001
    with pytest.raises(ValidationError):
        AccessRequest(**body, quantity={'amount':1,'unit':'tokens'})
    with pytest.raises(ValidationError):
        AccessRequest(resource=RESOURCE,reference='purchase-1')


@pytest.mark.asyncio
async def test_quantity_cannot_authorize_wrong_unit_excess_or_old_peer():
    owner=backend()
    owner.capabilities.return_value=Capabilities(SCOPE,('access','tokens'),('entitlement',))
    client=AccessAccounting(owner,clock=lambda:100)
    for quantity in (Quantity(2,'access'),Quantity(2**63-1,'tokens')):
        with pytest.raises(AccountingError,match='forbidden'):
            await client.check(SCOPE,RESOURCE,'purchase-1',quantity)
    owner.entitlement.return_value=replace(owner.entitlement.return_value,quantity=None)
    with pytest.raises(AccountingError,match='forbidden'):
        await client.check(SCOPE,RESOURCE,'purchase-1',Quantity(1,'access'))
