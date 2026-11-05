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

## Release channels

Successful main-push validation retains the validated Python wheel and source distribution and publishes
an immutable `test-<commit>` GitHub prerelease. Push a `vMAJOR.MINOR.PATCH`
tag at that tested commit to promote the exact files to a stable release,
without rebuilding. Repository visibility applies to all package assets.
Package metadata versions are preserved; these are GitHub distribution snapshots,
not automatic PyPI publication or service deployment.

Promotion requires the original Actions artifact (90-day requested retention;
organization policy may shorten it). Expired evidence fails closed: validate a
new main revision. The publisher verifies the run, source, workflow and artifact
digest independently of release metadata. Repository immutable releases must be
enabled. See the [shared release contract](https://github.com/hyperme-sh/.github/blob/7749591fccd30d46ba9b0adabe82114001c9d0de/actions/release-channel/README.md).

### Package preparation

`bash scripts/check-package.sh --fixtures` runs the existing source, fresh-wheel
and rebuilt-source-archive consumers without private Git credentials. Fixtures
are built from the exact clean Git revisions already pinned by this package;
the manifest records their digests and source provenance. The verifier checks
root metadata, the complete active lock graph and transitive wheel metadata.
Explicit private extras and unrecognized conditional pins fail closed.

The read-only pull-request workflow retains tested wheels, source archives and
artifact-derived runtime and installer contracts as Actions artifacts. It does
not publish releases. Owner and private dependency versions remain unchanged;
0.24 dependency alignment and stable release acceptance are unfinished.

`releases/qualification` records a verified prior immutable test snapshot and its
original Actions provenance. It is qualification evidence, not an accepted stable
release, and must not configure the stable release baseline variable.
`releases/prepared` identifies the exact prepared wheel by digest. Package tests
verify that binding and compare the rebuilt source archive's contract. Contracts
include runtime resources, Python constraints, dependencies, extras and entry
points. Dependency transitions require compatibility qualification before adoption.
Existing owner test boundaries and live/provider qualification requirements apply.

## Test qualification and stable acceptance

GitHub `test-<commit>` prereleases are development snapshots. Their embedded
package version does not reserve a stable version. Artifact and consumer evidence
belongs under `releases/qualification`. Owning-package and artifact validation
remain separate from stable release admission. Future test receipts must carry
an explicit non-stable classification.

`releases/accepted` and `SPANOPTICON_RELEASE_BASELINE_SHA` are reserved for an
actual immutable stable GitHub release. The pinned shared guard verifies the live
release channel, stable tag source and asset digests; a test snapshot cannot
become accepted through a provenance label. No stable baseline is recorded until
that release exists. Stable publication remains closed without a valid baseline;
first stable bootstrap and coordinated release qualification remain separate.
No stable version, approval prerequisite or deployment is introduced here.
