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

Main validation retains its exact qualified files in Actions artifacts. It does
not create GitHub releases or tags. Historical `test-<commit>` prereleases remain
qualification evidence and do not establish an accepted stable release.

Stable publication requires an explicit `vMAJOR.MINOR.PATCH` tag, the exact
successful main validation artifact, compatible declared contracts and an actual
immutable stable baseline. The publisher independently verifies that evidence;
successful caller jobs alone cannot establish acceptance. Missing evidence and
first-stable bootstrap remain closed. Package qualification, coordinated consumer
acceptance and runtime deployment remain separate.

### Package preparation

`bash scripts/check-package.sh --fixtures` runs the existing source, fresh-wheel
and rebuilt-source-archive consumers without private Git credentials. Fixtures
are verified existing 0.24 dependency artifacts; the manifest records their exact
source revisions, digests and original Actions provenance. The verifier checks
root metadata, the complete active lock graph and transitive wheel metadata.
Explicit private extras and unrecognized conditional pins fail closed.

The read-only pull-request workflow retains tested wheels, source archives and
artifact-derived runtime and installer contracts as Actions artifacts. It does
not publish releases. The private dependency graph is prepared on 0.24 using immutable Git pins and
matching artifacts. The current owner package candidate is 0.1.1.

`releases/qualification` records a verified prior immutable test snapshot and its
original Actions provenance. It is qualification evidence, not an accepted stable
release, and must not configure the stable release baseline variable.
`releases/prepared` records the prior 0.1.0 preparation. Package tests bind the
current wheel to `releases/candidate` and compare the rebuilt source archive's
contract. Contracts
include runtime resources, Python constraints, dependencies, extras and entry
points. An explicit qualification-only transition lists the old and new private
pins and binds them to the complete 0.24 fixture graph. Runtime bytes, Python
constraints, registry requirements, extras and entry points must remain unchanged.
Source, installed-wheel and rebuilt-archive consumers qualify this exact graph;
this does not waive stable admission or authorize arbitrary dependency changes.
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

### Actions qualification and stable publication

Main merges and workflow completion do not publish GitHub test releases. Exact
qualification files remain in Actions artifacts with finite retention. The pinned
publisher independently verifies a real immutable stable baseline and refuses
qualification snapshots, even if a caller job reports success. Existing valid
stable records are retained; no release, version change, deployment or human
approval prerequisite is introduced by this correction.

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

## Verify an Azure runtime release

The main-only **Publish the qualified runtime version to Azure** workflow
publishes the qualified image under the authorized `vX.Y.Z` in the release
registry. Supply the successful main `package.yml` run that qualified the version.
The publisher records the signed manifest and portable Sigstore bundle in its
successful run summary.

Decode the value labeled `ACR manifest base64` with the command below. Save the
**Verified Sigstore bundle** JSON block from the same run as
`runtime-release-bundle.json`. Set `WORKFLOW_SHA` to the full commit SHA of that
publishing workflow run. The manifest's `source_sha` identifies the image source.

```sh
printf '%s' "$MANIFEST_BASE64" | base64 -d > runtime-release-manifest.json
gh attestation trusted-root --hostname github.com > trusted-root.jsonl
repository_id=$(gh api repos/hyperme-sh/payments-access --jq '.id | tostring')
gh attestation verify runtime-release-manifest.json --repo hyperme-sh/payments-access \
  --bundle runtime-release-bundle.json --custom-trusted-root trusted-root.jsonl \
  --signer-workflow hyperme-sh/payments-access/.github/workflows/publish-azure-runtime.yml \
  --source-ref refs/heads/main --source-digest "$WORKFLOW_SHA" \
  --signer-digest "$WORKFLOW_SHA" --format json |
  jq -e --arg id "$repository_id" \
    '[.[].verificationResult.signature.certificate.sourceRepositoryIdentifier] == [$id]'
```

Confirm that the manifest's `test_run_id` names a successful `package.yml`
run for `source_sha`. For an authorized promotion, use
`docker buildx imagetools inspect IMAGE:prod --format '{{printf "%s" .Manifest.Digest}}'`
or the selected minor tag and repeat for `latest` in both registries. Each
result must equal the signed manifest's `digest` for the promoted version.
Deploy and pull using the selected tag.

## Container image selection

Container builds and CI select images by version or channel tag. CI checks
Dockerfiles, Compose files, and workflow image declarations for digest selectors.
A resolved digest may be recorded as provenance.
