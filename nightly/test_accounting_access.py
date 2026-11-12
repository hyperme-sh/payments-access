"""Installed Access contract composition; executed only by Infra nightly."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import pytest

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


@pytest.fixture(params=['internal','none','http'])
async def owner(request):
    path=Path(os.environ['ACCESS_ACCOUNTING_FIXTURE_SCRIPT'])
    sys.path.insert(0,str(path.parent))
    spec=importlib.util.spec_from_file_location('infra_access_fixture',path)
    fixture=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)
    fixture.environment(os.environ)
    def action(name):subprocess.run([sys.executable,str(path),name],check=True,timeout=90)
    action('reset-case')
    try:
        async with fixture.runtime(request.param) as runtime:
            runtime.action=action
            yield runtime
    finally:
        action('reset-case')
        sys.path.remove(str(path.parent))


async def check(owner, body=None, headers=None):
    return await owner.client.post('/api/v1/payments/v0/access',json=body or owner.body,
        headers=headers or owner.headers())


async def test_purchase_access_replay_and_revocation(owner):
    first=await check(owner)
    assert first.status_code==200 and first.json()['allowed'] is True
    again=await check(owner)
    assert again.status_code==200 and again.json()==first.json()
    balance=await owner.buyer.balance(owner.scope,'access')
    assert balance.consumed.amount==1 and balance.reserved.amount==0
    owner.action('reset-case')
    refused=await check(owner)
    assert refused.status_code==403


async def test_scope_reference_and_expiry_refusals(owner):
    assert (await check(owner)).status_code==200
    for body in (dict(owner.body,resource='listing:other'),dict(owner.body,reference='forged')):
        assert (await check(owner,body)).status_code==403
    for headers in (owner.headers(key=owner.config['other_key_id']),owner.headers(tenant=owner.config['other_tenant_id'])):
        assert (await check(owner,headers=headers)).status_code==403
    unknown=dict(owner.body,quantity={'amount':1,'unit':'unknown'})
    assert (await check(owner,unknown)).status_code==501
    owner.owner.clock=lambda:2**40
    assert (await check(owner)).status_code==410


async def test_unavailable_backend_refuses(owner):
    assert (await check(owner)).status_code==200
    owner.action('outage')
    assert (await check(owner)).status_code==503
