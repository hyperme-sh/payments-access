# TEST VM synthetic access

The [isolated fixture spec](https://github.com/hyperme-sh/spanopticon/pull/262)
follows the [service handoff rules](https://github.com/hyperme-sh/docs/blob/main/architecture/delivery-shapes.md).
Only a disposable, single-worker TEST VM can host payments_service.sandbox:create_sandbox
behind the scoped TEST Edge routes. It requires S3RCH_ACCESS_ENV=test-vm-synthetic,
PAYMENTS_UPSTREAM=mock, the TEST Keycloak issuer in KEYCLOAK_ISSUER and the fixed
S3RCH_SPANOPTICON_TENANT_ID. Never mount this in the regular application.

POST intent with resource fixture: followed by a lowercase UUID. Submit its intent
UUID and the same resource to receipt within 60 seconds. A successful response
simulates access for five minutes. Replays return the same expiry. Restart clears
everything. No payment evidence, wallet, real content unlock, durable grant or
provider interaction is involved. The fixture cannot confer production rights.
