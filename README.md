# Payments access

Intent and mock receipt checks for paid access to content or connections.
Package `payments-service` 0.1.0; factory `payments_service.app.create_app`;
entry point `python -m payments_service.main`.

`POST /api/v1/payments/v0/intent` returns a quote;
`POST /api/v1/payments/v0/receipt` checks a seeded mock transfer.
Both require a marketplace tenant and a verified purpose=`service` exchange JWT
whose tenant claim matches `X-Tenant-ID`. Raw API keys must first be validated
and exchanged by the credential owner; this service rejects raw keys. Health is `GET /api/v1/health/`. The edge routing contract is
`edge-routes.json`; `/api/v1/payments/v0` must take precedence over the separate
cash service's `/api/v1/payments` route.

Only `PAYMENTS_UPSTREAM=mock` is supported. There is no live chain verification,
funds movement, persistence or domain event publishing. The default mock transfer
registry is empty. Access expiry is a process-local record, not a SociACL grant.
Mock quotes and receipts must not be treated as real payment evidence.

When a request includes an amount, the [mock transfer check](docs/features/mock-transfers.md)
compares exact USDC values. Trailing fractional zeros do not affect the result.

## Development

Use Python 3.13 and uv 0.11.26 with read access to the seven pinned private
repositories named in `.github/workflows/package.yml`.

    uv sync --frozen
    bash scripts/check-package.sh

Tests run from source, a fresh normally installed wheel outside this checkout,
and a rebuilt source distribution. Both wheel payloads must match runtime bytes.
Tests inject mock transfers and disable database middleware; live database,
container, edge and consumer acceptance require separate validation.

Settings include `PAYMENTS_PAY_TO`, `PAYMENTS_ACCESS_TTL_SEC` (default 3600),
and `PAYMENTS_QUOTE_TTL_SEC` (default 900). The default recipient is a mock
placeholder; do not send funds to quote addresses from this implementation.

The main-only shared-runner workflow uses pinned actions, read-only contents and exact
repository credential headers. Actions remains disabled pending scoped
`DEPENDENCY_READ_TOKEN` access and shared-runner qualification.

## Release tags

Each main merge builds and checks one runtime. The serialized publisher takes
the major and minor from pyproject.toml and reserves the next patch with a Git
tag. It copies the same version to ghcr.io/hyperme-sh/payments-access and
acrfybereus2cg47.azurecr.io/payments-access and reports any mirror differences.
A new patch requires an unused tag in both registries before Git reservation.
Retries reuse the reserved Git tag and leave existing versions untouched.
Every write uses the local build checked in that run, including on retries.
A retry fills missing versions and refreshes both latest tags from that build.
Existing versions can differ from a rebuild and are never copied into latest.
Mirror differences produce warnings only.
Only the current main commit advances latest.
The Infra TEST updater polls ACR. Publishing does not deploy production.

### Package preparation

`bash scripts/check-package.sh --fixtures` runs the existing source, fresh-wheel
and rebuilt-source-archive consumers without private Git credentials. Fixtures
are verified existing 0.24 dependency artifacts; the manifest records their exact
source revisions, digests and original Actions provenance. The verifier checks
root metadata, the complete active lock graph and transitive wheel metadata.
Explicit private extras and unrecognized conditional pins fail closed.

Package CI exercises the source, installed wheel and wheel rebuilt from the source archive. The immutable release tag identifies the published version. The historical qualification and preparation records remain accessible in Git. [Historical release records](https://github.com/hyperme-sh/payments-access/tree/bfc7d869a119f98e3ab678ac412f345481aec8d3/releases)

## Neutral accounting access

`POST /api/v1/payments/v0/access` accepts `resource`, `reference`, and
`quantity: {amount, unit}`. The authenticated exchange subject and tenant own the
reference; request bodies cannot select a different identity. Every request
rechecks the current entitlement, including repeated requests after revocation.
This endpoint is read-only and does not charge or create persistent grants.
Quantity is checked against the current entitlement's amount and unit; older peers
that omit quantity are refused. It is not a client-supplied price.

Select `PAYMENTS_ACCOUNTING_BACKEND=internal|none|http` explicitly. The default
`disabled` rejects accounting access and preserves the existing empty mock path.
Internal/none use an operator-provisioned `ACCOUNTING_DATABASE_URL`; HTTP uses
`ACCOUNTING_URL` and `ACCOUNTING_TOKEN`. No fallback occurs on backend failure.
`PAYMENTS_ACCOUNTING_UNITS` lists compatible units (default
`access,tokens,milliseconds`). None is an isolated lab backend, not authorization
bypass. Backend schema and quota provisioning belong to Infra.

For legacy input, the new endpoint alternatively accepts explicit `asset: USDC`
and `amount`, mapping exactly to integer `micro-USDC` (six decimals). This must
be advertised by the configured backend. Mixing that form with `quantity` is
rejected. Existing legacy endpoints retain their behavior; no live provider or
chain adapter is added. Neutral access emits no payment or grant events.

## Unpublished neutral snapshot

`python scripts/prepare_snapshot.py OUTPUT` prepares an allowlisted source tree
without private fixture wheels, deployment files, release records or hosted
provider modules. It retains neutral contributor guidance and exact dependency
pins. The package harness builds this tree and runs the existing installed unit
and contract consumers against its wheel. The same harness is used by the
registered `payments-access-installed` nightly adapter; accounting coverage
continues in its existing adapter.

The snapshot's `distribution.json` inventories dependencies and unresolved license
and notice decisions. Owner code now has Apache-2.0 LICENSE/NOTICE, retained in the prepared source and built distributions. Private dependencies still
require authorized access. Redistribution and anonymous installation are not
established. A bounded credential-pattern scan runs over every prepared file;
this preparation changes no visibility, history, version or publication policy.

## Container image selection

Container builds and CI select images by version tag or `:latest`. CI checks
Dockerfiles, Compose files, and workflow image declarations for digest selectors.
