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

### Git dependency attribution

`distribution/dependency-attribution.json` identifies the eight Git dependencies by
their resolved `uv.lock` revisions. The snapshot includes upstream legal texts from
each source, including standalone accounting and the tagged `operator-ban-store`
package. It verifies the source references and retained text hashes.

`distribution/registry-attribution.json` covers the 140 locked universal wheels.
Each contains legal text verified against the corresponding archive hash. Inline,
bundled and transitive obligations still require review.

From the owning repository checkout, the offline collector reads existing
archives without installation or execution (the collector itself is not bundled
in the prepared source snapshot):

    python scripts/collect_registry_notices.py uv.lock /path/to/wheels /new/output

It refuses changed archives, duplicate members, escaping paths, symbolic legal
links and oversized legal files. Output must be new. The resulting directory
contains only the inventory and legal texts, not package binaries or sources.
Snapshot construction requires coverage of every locked universal-wheel package
and validates locked artifact metadata and retained text hashes. A lock update
requires refreshing this inventory from the new exact archives.

### Remaining registry source texts

`distribution/source-attribution.json` covers the 27 locked packages without a
universal wheel. The inventory retains legal texts from 26 source archives.
The lock has no source archive for psycopg-binary.

From the owning repository checkout, regenerate from existing archives with:

    python scripts/collect_source_notices.py uv.lock distribution/registry-attribution.json /path/to/archives /new/output

Source-only status is separate from binary status in the prepared inventory.
These texts do not clear any platform wheel, bundled/inline material, complete
corresponding-source requirement or replacement arrangement. The prepared output
contains legal texts only, not source archives, binary packages or a source offer.

### Psycopg binary platform notices

`distribution/platform-attribution.json` records all 33 locked psycopg-binary
3.3.7 wheels. Each original archive hash is verified; every wheel contains one
retained legal file, bound to that exact artifact URL, size and hash. The offline
collector reads archives without installing or loading any native binary:

    python scripts/collect_registry_notices.py --platform-package psycopg-binary uv.lock /path/to/wheels /new/output

Run this from the owning source checkout. Snapshot validation requires every
locked wheel for each recorded package and checks retained text bytes. Other
packages' platform variants remain unreviewed. These 33 files do not establish
complete bundled-library attribution, corresponding source or replacement
arrangements. The missing psycopg-binary source archive and overall redistribution
status remain unresolved; the prepared inventory reports platform-file coverage
separately from its source and overall status.

### Additional platform variants

The platform inventory also retains original legal texts from every locked
MarkupSafe (90) and ckzg (24) wheel. These are artifact-specific texts, not clearance of bundled
code, inline notices, corresponding source or replacement obligations. No wheels
are installed or retained in the prepared snapshot. Existing source and overall
blocked status remain separate from platform-file coverage.
