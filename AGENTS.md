# Payments access — agent notes

Standing operating rules live in [FyberLabs/infra/AGENTS.md](https://github.com/FyberLabs/infra/blob/main/AGENTS.md). Design, architecture, and the public roadmap live in [hyperme-sh/docs](https://github.com/hyperme-sh/docs).

## Local development

Read [README.md](README.md). Preserve product service authentication, tenant isolation, and mock-only upstream behavior. Run `bash scripts/check-package.sh`. Use injected mock transfers; no live payment, chain, provider, or deployment work.

## Container publication (this repo)

Follow the Infra publication rules and the [release tags section](README.md#release-tags).
Issue #70 replaces the manual signed registry mirror and GitHub prerelease records.
Main CI owns automatic patch tags and publication to both registries.
Keep the main-only Azure federation binding in the called workflow.
Manual tag or release operations require Chris's explicit authorization.
Production deployment remains separate in Infra.
