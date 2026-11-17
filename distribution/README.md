# Payments access

A tenant-scoped content access service. Neutral accounting access is available at
`POST /api/v1/payments/v0/access`. Existing mock quote and transfer routes remain
available under the same prefix. Authentication requires a verified service
exchange JWT matching the request tenant. Raw keys are rejected.

Only mock transfers are supported. This package does not move funds or include
hosted payment providers. Select the accounting backend explicitly; disabled is
the default. Backend schema and quota provisioning belong to the operator.

## Prepared distribution

This is an unpublished source snapshot, not a public release. Python 3.13 and
Hatchling build the unchanged package version. `uv build` builds its wheel and
source archive. The private Git dependencies retain their exact source pins.
Installation requires authorized dependency access; anonymous installation has
not been established. No private dependency wheels are bundled.

`distribution.json` lists the locked dependency graph, declared requirements and
unresolved distribution decisions. Owner code is licensed under Apache-2.0; LICENSE and NOTICE are retained in source and built distributions. Dependency redistribution remains blocked pending review of every dependency's license and required notices. This preparation does not change repository visibility, history, tags or release authority.

### Pinned Git dependency attribution

`distribution/dependency-attribution.json` records the eight Git dependencies at
exact `uv.lock` revisions. Seven have upstream legal texts retained byte-for-byte
under `distribution/dependency-licenses`, with source paths and SHA-256 hashes.
The pinned User service revision has no legal text for `operator-ban-store`;
that entry stays unresolved. No dependency version is changed to obtain a newer
license. Snapshot preparation rejects changed pins, missing rows, altered texts
and paths outside the legal-text directory.

This inventory does not clear redistribution: registry dependencies, inline
copyright notices and transitive or bundled obligations still need review.
Fixture wheels exercise package contracts only and do not establish upstream
licensing. Private access, history clearance and publication remain separate.

`distribution/registry-attribution.json` starts registry attribution with the
locked HTTPX 0.28.1 and Psycopg 3.3.7 pure-Python wheels. Their downloaded archive
SHA-256 values were checked against `uv.lock`; the exact contained legal texts
are retained with member paths and hashes. Snapshot validation binds each record
to its locked wheel and checks retained bytes. This is two of 184 locked registry
packages, not all registry distributions or platform variants. Psycopg's retained
LGPL text does not clear corresponding-source or replacement obligations, nor
the separate native `psycopg-binary` package and its bundled libraries.
