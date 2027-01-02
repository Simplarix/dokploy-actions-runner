# Changelog

## Unreleased

- Adds passwordless `sudo` for the `runner` account and explicitly restores
  Docker's default container capabilities while keeping non-root startup,
  dropped capabilities and no host, Docker socket or privileged access.

## v0.3.3 — 26 December 2026

- Updates Actions Runner to 2.339.1 and the embedded Node runtime to 24.24.0,
  including the upstream Node and .NET security fixes.
- Refreshes Ubuntu 24.04 and rebuilds Git LFS with Go 1.27.5 and x/net 0.64.0.
- Updates npm to 11.21.3 with tar 8.2.1 and replaces promzard with a loader
  that binds a fixed set of context names for npm init templates.
- Pins the refreshed AMD64 and ARM64 image. Recreate existing deployments
  to use the update.

## v0.3.2 — 30 November 2026

- Rebuilds the runner image with the reviewed Ubuntu 24.04 and Go 1.27.4
  digest updates from Dependabot, including current Ubuntu package updates.
- Publishes image revision `r4` for AMD64 and ARM64 and updates the Dokploy
  blueprint pin and metadata. Existing deployments require recreation.

## v0.3.1 — 16 November 2026

- Patches the documented Critical and twelve High image findings in Git LFS,
  bundled npm dependencies and .NET servicing packages on AMD64 and ARM64.
- Installs available Ubuntu package security updates and retains the 24.04 LTS
  baseline, with automatic Dependabot digest updates and deliberate distribution upgrades.
- Adds daily image scans that fail on High/Critical findings, complete scan
  artifacts, and an offline Git LFS content round-trip regression check.

## v0.3.0 — 16 November 2026

- Switches to a first-party Ubuntu image with Runner 2.338.2, embedded Node
  24.22.3 and Git LFS 3.8.1. Removes the unused Node20 and Alpine Node slots.
- Replaces Runner self-updates with digest-pinned image updates.

- Reports ordinary Node updates as workflow warnings and in the job summary
  while retaining failures for Node security updates, unknown security metadata,
  Runner/image changes and technical errors. Checks every newer stable Node
  release so later ordinary releases cannot hide pending security updates.

## v0.2.0 — 2 November 2026

- Updates the public multi-architecture upstream image to Runner 2.338.2 and
  embedded Node24 24.22.1, pinned by index digest.
- Selects embedded Node24 for default shell steps without replacing Node20
  binaries or disabling runner self-updates. Retained EOL runtimes and scanner
  findings are documented explicitly.
- Fixes update monitoring when the Node release index includes alpha/RC builds.
- Updates the pinned setup-python action to 7.1.0.
- Adds executable runtime inventories, daily update detection, native AMD64/ARM64
  CI, and opt-in real GitHub JavaScript/lifecycle smoke tests.
- Aligns the service name and TOML environment format with the published Dokploy
  catalog; documents the local-service rename and Node18 → Node24 migration.
- Consolidates image updates, validation and rollback in one maintenance guide;
  retains historical review/scans in the linked PR snapshot.

## v0.1.0 — 17 October 2026

First regular release of the community-maintained Dokploy template.

- Deploys independent GitHub repository or organization runners with configurable
  names, labels and existing organization groups.
- Uses the maintained upstream runner image, pinned to
  `2.338.0-ubuntu-noble` and its multi-architecture digest.
- Validates startup configuration and explicitly forwards required Dokploy
  environment values, including the registration PAT.
- Runs as non-root without privileged mode, host Docker socket access or shared
  runner-state volumes.
- Includes automated configuration and offline lifecycle checks, example workflows,
  setup/security documentation and MIT licensing for original files.
- Records successful repository-runner use in Dokploy and repeat job execution
  after Stop → Deploy. Organization groups, parallel live deployments, catalog
  import and full shutdown deregistration remain unverified live.

No runtime configuration or image change was made since `v0.1.0-rc.1`. Docker
container jobs/actions, service containers and local Docker builds are unsupported
by the defaults. See [validation](docs/MAINTENANCE.md#reviewed-baseline) and [security](SECURITY.md).

## v0.1.0-rc.1 — 17 October 2026

Initial release candidate with automated configuration validation and mocked
container lifecycle tests on ARM64 and AMD64.
