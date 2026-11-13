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
unresolved distribution decisions. No root license has been granted in this
repository. Redistribution is blocked pending the owner's license choice and
review of every dependency's license and required notices. This preparation does
not change licenses, repository visibility, history, tags or release authority.
