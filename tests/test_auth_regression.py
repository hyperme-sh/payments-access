import time
import uuid

import jwt
import pytest

from payments_service.auth import TENANT_CLAIM
from controlplane_identity.security.api_key_exchange_jwt import ISSUER


@pytest.mark.parametrize('endpoint', ['intent', 'receipt'])
@pytest.mark.parametrize('credential', ['header', 'bearer', 'missing_tenant', 'wrong_tenant', 'conflicting_tenant', 'wrong_secret', 'expired', 'wrong_issuer', 'missing_purpose', 'wrong_purpose', 'valid'])
async def test_verified_tenant_service_credential(http_client, tenant_a, app, endpoint, credential):
    now = int(time.time())
    claims = {'sub': 'apikey:test', 'iss': ISSUER, 'exp': now + 300,
              'spanopticon_auth': 'api_key', 'purpose': 'service', TENANT_CLAIM: str(tenant_a)}
    secret = 'test-api-key-exchange-secret-min-32-chars!!'
    if credential == 'missing_tenant':
        claims.pop(TENANT_CLAIM)
    elif credential == 'wrong_tenant':
        claims[TENANT_CLAIM] = str(uuid.uuid4())
    elif credential == 'conflicting_tenant':
        claims['tenant_id'] = str(uuid.uuid4())
    elif credential == 'wrong_secret':
        secret = 'incorrect-secret-value-at-least-32-characters'
    elif credential == 'expired':
        claims['exp'] = now - 60
    elif credential == 'wrong_issuer':
        claims['iss'] = 'https://untrusted.example'
    elif credential == 'missing_purpose':
        claims.pop('purpose')
    elif credential == 'wrong_purpose':
        claims['purpose'] = 'renter'
    headers = {'X-Tenant-ID': str(tenant_a)}
    if credential == 'header':
        headers['X-Api-Key'] = 'anything.anything'
    elif credential == 'bearer':
        headers['Authorization'] = 'Bearer anything.anything'
    else:
        headers['Authorization'] = 'Bearer ' + jwt.encode(claims, secret, algorithm='HS256')
    result = await http_client.post('/api/v1/payments/v0/' + endpoint, headers=headers,
                                   json={'resource': 'content:essay:welcome', 'txRef': '0xreceiptstub'})
    assert result.status_code == (200 if credential == 'valid' else 401), result.text
    if credential != 'valid':
        store = getattr(app.state, 'access_grants', None)
        assert store is None or store.get(tenant_a, 'content:essay:welcome') is None
