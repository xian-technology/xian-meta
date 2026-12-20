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
payments, contract rollback, BDS recovery, governed fees, private transfers,
block ordering, crash and quorum recovery, observer catch-up and nonce
cancellation. Full qualification broadens the application and governance
checks and includes state patches, resource limits, snapshot restoration,
replay and live pruning on an isolated network.

Branch and pull request validation runs a smaller smoke test. Localnet Safety
and the tagged release gate run the full suite. See the [trigger table](../../xian-docs-web/node/localnet-e2e.md#when-each-suite-runs)
for the schedule and manual entry points.

`make release-safety` runs repository validation and the full native suite.
The E2E run produces phase evidence and a node report.

## Source Of Truth

- Public docs: `xian-docs-web/node/localnet-e2e.md`
- Harness implementation: `xian-stack/scripts/localnet-e2e.py`
- Backend wrapper: `xian-stack/scripts/backend.py`
- Make targets: `xian-stack/Makefile`
