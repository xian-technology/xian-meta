# Localnet E2E Runbook

This note records the current cross-repo validation shape for local multi-node
networks. The detailed operator-facing documentation lives in
`xian-docs-web/node/localnet-e2e.md`.

## Current Validation Flows

From `xian-stack`:

```bash
# Core five-validator chain suite
make localnet-e2e

# Full five-validator whole-stack harness
make localnet-e2e LOCALNET_E2E_SUITE=full

# Release-grade validation gate
make release-safety
```

`make localnet-e2e` defaults to the core chain lifecycle checks. These cover
payments, contract rollback, BDS recovery, governed fees, treasury payout delays and
cancellation, private transfers, block ordering, crash and quorum recovery,
observer catch-up and committed nonces. Full runs each core phase once in the same
relative order. It adds application and governance checks, state patches,
resource limits, snapshot restoration, replay, isolated live pruning and a
governed protocol upgrade. The `upgrade` suite runs only that last phase.

In `xian-stack`, Validate runs smoke on branch pushes and pull requests.
Localnet Safety adds core on pull requests targeting `main` and full on
every push to `main` and nightly at 02:17 UTC. Manual runs can select any suite and default to
full. The release gate requires full on `v*`
tags. Validator Rehearsal builds the validator image and runs
`make validator-e2e` (standard and MatRiCT) on pushes to `main`, `v*` tags
and manual runs. See the [trigger table](../../xian-docs-web/node/localnet-e2e.md#in-ci).

`make release-safety` runs repository validation and the full native suite.
The E2E run produces phase evidence and a node report.

## Source Of Truth

- Public docs: `xian-docs-web/node/localnet-e2e.md`
- Harness implementation: `xian-stack/scripts/localnet-e2e.py`
- Backend wrapper: `xian-stack/scripts/backend.py`
- Make targets: `xian-stack/Makefile`
