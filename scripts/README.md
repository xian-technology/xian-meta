# Scripts

## Purpose

Small checks and helpers for the whole workspace.

## Contents

- `bootstrap_workspace.py`: reads `../workspace-repos.json` and clones missing
  sibling repos into the expected local layout, or prints commands with
  `--dry-run`
- `check_repo_conventions.py`: checks required root files (including a
  `LICENSE` with the repo's license: MIT, or the `license` exception the
  manifest records with a `license_reason`) and root README section headings
  across repos declared in `../workspace-repos.json`
- `check_release_helper_parity.py`: checks that the SDK and linter release
  helpers remain byte-identical; edit both copies together until they use a
  shared published helper
- `check_release_catalog.py`: compares `../release-units.json` with the packages,
  dependencies and release workflows of the repos, so a new package or a release
  workflow without the shared steps cannot be missed. It also checks the format
  of every changelog and refuses entries above a version that has no tag yet. It names the checkouts it could not find
- `check_smoke_pins.py`: refuses a checkout that is older than the last release of
  its repo, so the nightly wallet check cannot stay on old code
- `action_pins.py`: writes the commits in `../action-pins.json` into the workflows
  of all repos (`sync`), looks up newer ones (`update`) and is a CI check (`check`)
- `release_steps.py`: the steps behind the shared release actions in
  `../.github/actions`. Each action selects Python 3.14 for the helper
  and leaves the caller's interpreter selection in place
- `protect_tags.py`: keeps the tags of the release repos from being moved or
  deleted on GitHub. It needs an administrator's `gh` login
- `changelog.py`: dates the unreleased entries of a `CHANGELOG.md` for a release.
  The orchestrator in `xian-stack` reads the next version through it. The format is described in
  [REPO_CONVENTIONS.md](../docs/REPO_CONVENTIONS.md#changelog)
- `check_rust_toolchain_parity.py`: checks that every Rust toolchain pin in
  the `xian-contracting` workflows equals the Rust version of the xian-stack
  node image, so CI, release wheels and the node build use one compiler
- `check_python_except_compat.py`: finds `except A, B:` without parentheses, which
  Python before 3.14 rejects
- `check_consensus_constant_parity.py`: checks that each consensus rule
  repeated across repos and languages (voting power and member caps, fee
  ceilings and defaults, chi minimums, the nonce bound, the execution policy
  identifiers, the hybrid account wire tags and sizes, account proof and
  signature costs, MatRiCT genesis pins, the simulation payload limit, the
  size and number limits, the chi margins of the clients, and the settings of
  both genesis bundles in the network parameters page) has
  one value in the contracts, Python and Rust node code, the VM, the SDKs
  and the reference docs. Integer expressions, byte and text literals and
  constant names defined in the same file are evaluated; move a definition
  and update its entry here. CI checks out every repo a definition reads
- `report_workspace_shas.py`: reports resolved sibling Git refs and SHAs for
  local debugging and CI job summaries
- `graphify_workspace.py`: checks working-file and graph freshness, and
  refreshes directed local Graphify indexes for non-exempt repos
- `benchmark_code_graphs.py`: compares existing isolated Graphify and GitNexus
  indexes against the source-reviewed caller fixtures in `tests/fixtures/`
- `verify_test_isolation.py`: runs two coordinated pytest processes against the
  actual ABCI and contracting fixtures, checking that one process can flush its
  storage and delete its node home without affecting the other. It also checks
  that the next test receives fresh directories. `isolation_probe.py` supplies
  the temporary tests; it is not a standalone test suite.

## Isolation Check

Run the isolation check after installing each repository's test environment:

```bash
python3 scripts/verify_test_isolation.py --workspace-root ..
```

It uses each repository's `.venv/bin/python`. Use `--repo xian-abci` or
`--repo xian-contracting` to select a repository, and
`--python xian-abci=/absolute/path/to/python` to override its interpreter.
The check requires a supported POSIX node platform and removes its temporary
probes and child processes, including on failure.

## Notes

- Keep this folder limited to helpers for the whole workspace.
