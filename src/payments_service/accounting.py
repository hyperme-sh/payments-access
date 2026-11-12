"""Read-only scoped access decisions; never cache authorization or move funds."""
import os
import time
from decimal import Decimal

from controlplane_accounting import AccountingError, Quantity, Scope, assert_scope
from controlplane_accounting.config import configured_backend

from payments_service.settings import sanitize_amount


def legacy_quantity(asset: str, amount: str) -> Quantity:
    """Explicit exact USDC -> micro-USDC mapping, never currency conversion."""
    if asset != 'USDC':
        raise AccountingError('unsupported')
    parsed = sanitize_amount(amount)
    if parsed is None:
        raise AccountingError('invalid_request')
    return Quantity(int(Decimal(parsed) * 1_000_000), 'micro-USDC')


class AccessAccounting:
    def __init__(self, backend, *, clock=time.time):
        self.backend, self.clock = backend, clock

    async def check(self, scope: Scope, resource: str, reference: str, quantity: Quantity):
        if quantity.amount <= 0:
            raise AccountingError('invalid_request')
        capabilities = await self.backend.capabilities(scope)
        assert_scope(scope, capabilities.scope)
        if 'entitlement' not in capabilities.operations or quantity.unit not in capabilities.units:
            raise AccountingError('unsupported')
        result = await self.backend.entitlement(scope, resource)
        assert_scope(scope, result.scope)
        if (result.resource != resource or result.entitlement_id != reference
                or result.allowed is not True):
            raise AccountingError('forbidden')
        if (result.quantity is None or result.quantity.unit != quantity.unit
                or result.quantity.amount < quantity.amount):
            raise AccountingError('forbidden')
        if result.expires_at <= self.clock():
            raise AccountingError('expired')
        return result

    async def aclose(self):
        close = getattr(self.backend, 'aclose', None)
        if close is not None:
            await close()


def configured_access():
    mode = os.environ.get('PAYMENTS_ACCOUNTING_BACKEND', 'disabled')
    if mode == 'disabled':
        return None
    config = dict(os.environ)
    config['ACCOUNTING_BACKEND'] = mode
    # Operation authorization here is read-only. Tenant and subject are taken
    # exclusively from the authenticated exchange grant at the owner boundary.
    backend = configured_backend(config, authorize=lambda scope, op: op in ('capabilities','entitlement'),
        units=tuple(config.get('PAYMENTS_ACCOUNTING_UNITS','access,tokens,milliseconds').split(',')))
    return AccessAccounting(backend)
