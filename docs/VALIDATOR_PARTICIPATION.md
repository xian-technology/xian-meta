# Validator participation and downtime

## Decision for fresh networks

Use native observations for incident response. Keep downtime penalties inactive.
Operators can use governance while a quorum remains available. The application
continues to handle included duplicate-vote evidence independently.

In the native test
[`a_valid_commit_can_omit_any_one_of_five_healthy_signers`](../../xian-abci/malachite-node/src/consensus/tests.rs),
five equal-power validators precommit the same block in the same round. The
verifier accepts every four-vote subset, including one that omits each
individual signer. It rejects each three-vote subset. An observer using just
the committed certificate would attribute a miss to a different healthy
validator depending on which votes arrived first.

## What operators can establish

| Observation | Supported conclusion | Limitation |
| --- | --- | --- |
| Local successful precommit | The signer signed at that height | Delivery and inclusion remain unknown |
| Entry in a verified certificate | A validator signed the certified value | Other voters may have signed too |
| No recent local signature while eligible | Investigate the node, clock, peers and signer | Local measurements reset and can be unavailable |
| Peer reports of a missing vote | Investigate propagation and connectivity | A partition or selective delivery can give the same reports |
| Verified duplicate votes | Apply the existing consensus evidence rules | This proves conflicting actions, a separate offense |

The node reports local observations. The CLI and monitoring rules interpret
them. The governance console labels stored downtime values inactive and
omits them from the policy editor. Neither telemetry nor peer reports enter
block execution. Keep trigger thresholds independent of economic policy.

## Requirements for any future automatic action

First define the duty. A proposal to reward included work, an explicit
availability challenge and a penalty for absence have different semantics.
A signed response can show participation. Even a quorum reporting a timeout
cannot distinguish censorship from a silent validator without extra
assumptions. Requiring every signature would let a single unavailable
validator prevent finality.

For a proposed duty, require these review gates before changing consensus.

1. Specify the chain and roster at the duty height, eligible signing keys,
   duty window, rounds, nil votes, activation delays and changes of power.
   Decide which positive records are replayable and how an operator contests
   an omission. Explain the assumptions about message delivery and censorship.
2. Define what the block commits and how every replica validates it with
   bounded bytes and execution cost. A node replaying certified history must
   reach the same result without local logs, wall clocks or monitoring data.
3. Preserve the required evidence across pruning and snapshot recovery until
   the complete challenge and unbonding windows expire. Define how unresolved
   cases affect stake release and test epoch transitions and key rotation.
4. Exercise delayed precommits, conflicting views, deliberate exclusion,
   offline minorities, observer outages and network partitions. A valid
   alternative certificate for the same block must never change culpability.
   Test whether removals can break the remaining quorum or unfairly penalize
   delegators. Reject the design if honest conduct can produce a penalty.
5. Require a reviewed protocol decision and coordinated activation across
   the node, application, validator contract and governance clients. Changing
   a stored threshold alone cannot activate a new duty.

## Release rehearsal

On an isolated network, stop one signer while retaining more than two thirds
of voting power elsewhere. Check for the appropriate target, session or
progress alert. Restart and confirm a new participation baseline, then test
a syncing node and an unsigned replica. Confirm identical finalized roots
and no downtime penalties. Separately qualify signer journal recovery and
duplicate-vote handling in the [launch plan](MAINNET_LAUNCH_PLAN.md).
