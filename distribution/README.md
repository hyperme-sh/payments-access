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

`distribution/registry-attribution.json` inventories all 151 universal wheels
selected from the 184 locked registry packages. Archive SHA-256 values are checked
against `uv.lock`; 150 wheels contain 168 retained legal-text files. The selected
Streamlit wheel contains no matching legal file and remains explicitly unresolved.
The other 33 packages and all platform-specific artifacts remain unreviewed.
Inline copyright and bundled/transitive obligations are not cleared by this scan.
Psycopg's LGPL text alone does not satisfy source/replacement obligations.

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

`distribution/source-attribution.json` records the 33 packages without universal
wheels plus Streamlit, whose universal wheel has no matching legal file. Of these
34 entries, 32 locked source archives contain 133 retained legal files. Streamlit's
source archive also lacks matching legal text, and psycopg-binary has no source
archive in the lock. Both stay unresolved. Original source archives are hash-checked
and inspected without extracting or running code; identical repeated legal members
are retained once, while conflicting duplicates and links are refused.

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

### Streamlit upstream license supplement

The original Streamlit LICENSE is retained from official tag 1.66.1, resolved to
commit `ca6718b7d3d788c31c97d1bc9144fd8388168f57`. Three source files match byte-for-byte
between that commit and each exact locked wheel/source archive: `__init__.py`,
`errors.py` and `runtime/metrics_util.py`. The six hashes, artifact identities and
original legal hash are recorded in `distribution/upstream-attribution.json`.
This establishes a version-bound upstream text supplement, not complete bundled
frontend or inline attribution. The original archives' missing-text results stay
unchanged; `upstream_legal_status` reports the retained supplement separately.

From the owning source checkout, recheck existing archives and an independently
obtained copy of the recorded upstream files without installing or executing code:

    python scripts/verify_upstream_notices.py distribution/upstream-attribution.json /path/to/upstream /path/to/streamlit.whl /path/to/streamlit.tar.gz --package streamlit

Prepared output includes the public license and provenance only, not upstream
Python code or archive binaries. The verifier itself is not in the prepared source
snapshot. Complete redistribution, source-history and image review remain open.

### Operator contract matching-runtime supplement

The pinned operator-ban-store revision has no legal text. The owning package at
`a36ec82f83b4500c420316d2d59c575ac382b18b` now contains original LICENSE and NOTICE
files. Its entire `src` tree is identical to the locked revision
`4bac0ba16e029df058498b1926d57c10b9d66e16`; Git tree/blob identities and SHA-256
values are recorded in `distribution/matching-source-attribution.json`.
The original legal files are retained from that later licensed package revision.

This is a matching-runtime-only supplement. Packaging metadata and tooling differ,
and the pinned revision's missing-text status remains unchanged. Neither the pin
nor the package version changes; complete historical-package, transitive and
redistribution review remains open. The prepared inventory reports
`matching_runtime_legal_status` separately, without asserting full clearance.

From the owning checkout, verify existing local Git objects without checking out,
building or executing either source revision:

    python scripts/verify_git_legal_binding.py distribution/matching-source-attribution.json /path/to/repository --package operator-ban-store

The verifier and external runtime code are not bundled into the prepared snapshot.

### Additional platform variants

The platform inventory also retains original legal texts from every locked
MarkupSafe (90), ckzg (24) and watchdog (10) wheel: 124 hash-checked archives
and 134 legal files. These are artifact-specific texts, not clearance of bundled
code, inline notices, corresponding source or replacement obligations. No wheels
are installed or retained in the prepared snapshot. Existing source and overall
blocked status remain separate from platform-file coverage.

The same platform inventory now covers every locked cffi (62), orjson (30)
and cbor2 (41) wheel, retaining 193 original legal files from 133 archives.
Each text is bound to its exact locked archive and original member path. This
adds platform-file coverage only; bundled/inline attribution and complete
source/replacement obligations remain unresolved.
