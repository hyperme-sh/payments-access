# Payments access — agent notes

Standing operating rules live in [FyberLabs/infra/AGENTS.md](https://github.com/FyberLabs/infra/blob/main/AGENTS.md). Design, architecture, and the public roadmap live in [hyperme-sh/docs](https://github.com/hyperme-sh/docs).

## Local development

Read [README.md](README.md). Preserve product service authentication, tenant isolation, and mock-only upstream behavior. Run `bash scripts/check-package.sh`. Use injected mock transfers; no live payment, chain, provider, or deployment work.

## Container publication (this repo)

On `main`, CI publishes `ghcr.io/hyperme-sh/payments-access/runtime:sha-<revision>` and moves `:latest` only when that revision is still the branch tip. Qualification prereleases use GitHub tags `test-<revision>` with `release-manifest.json` (`channel: latest`; older manifests may still say `test`). This repository does not publish environment channel aliases (`:test`, `:prod`, `:staging`, `:dev`) or create `vX.Y.Z` git tags from its workflows.

## Azure runtime promotion

The `publish-azure-runtime.yml` dispatch workflow mirrors an authorized `vX.Y.Z` image into ACR after binding to a successful `package.yml` qualification run. Follow README instructions to verify signed manifests; manual tag or release operations require Chris's explicit authorization per infra rules.