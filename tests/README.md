# Tests

## Purpose

Tests of the workspace scripts in [`scripts/`](../scripts/README.md).

## Contents

- `test_repo_conventions.py`, `test_bootstrap_workspace.py` — conventions and cloning, with
  temporary workspaces
- `test_graphify_workspace.py` — freshness of code graphs, with temporary Git repositories
- `test_release_catalog.py`, `test_release_helper_parity.py` — release units and helpers
- `test_changelog.py`, `test_smoke_pins.py` — changelogs and the pins of the nightly wallet check
- `test_release_steps.py` — the shared release actions, with stand-ins for `gh` and `npm`
- `test_action_pins.py`, `test_protect_tags.py` — pinned actions and protected tags
- `test_consensus_constant_parity.py`, `test_rust_toolchain_parity.py`,
  `test_python_except_compat.py` — values and syntax shared by several repos
- `test_test_isolation_verifier.py` — the isolation check
- `fixtures/code_graph_cases.json` — callers checked by hand for the code graph comparison

## Notes

- Run `python3 -m unittest discover -s tests` from the repo root.
- Each code graph case names the production source it covers, and counts repeated calls of one
  caller once. Pinned revisions keep a changed source tree from silently invalidating the
  answers. The native-binding case tests an edge from Python to Rust on purpose.
- The comparison uses existing isolated indexes. It installs nothing and edits no code.
  [docs/CODE_GRAPH_COMPARISON.md](../docs/CODE_GRAPH_COMPARISON.md) explains how to repeat it
  and the limits of this small sample.
