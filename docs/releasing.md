# Releasing payments-access

Runtime releases are container images in `ghcr.io/hyperme-sh/payments-access/runtime`. There is no Python package, wheel, or prepared-snapshot distribution for the service image.

- **Main** publishes immutable `sha-<revision>` tags and moves `:latest` only when that revision is still the branch tip.
- **Version tags** (`vX.Y.Z`) follow the shared publisher described in [FyberLabs/infra/AGENTS.md](https://github.com/FyberLabs/infra/blob/main/AGENTS.md). This repository does not publish environment channel aliases such as `:test`, `:prod`, `:staging`, or `:dev`.
- **Qualification** uses GitHub prereleases named `test-<revision>` with `release-manifest.json`. New records use `channel: latest`; historical manifests that still say `channel: test` remain valid evidence.

Public container publication and remaining Apache repositories are tracked in [FyberLabs/infra#993](https://github.com/FyberLabs/infra/issues/993).

Pull-request and `main` checks build and test the source, including any clean-source or secret scan already in those jobs, and then discard temporary distribution files. They do not retain or publish package artifacts.

The owner version policy workflow runs on tag pushes. CI does not auto-create or move `vX.Y.Z` git tags.