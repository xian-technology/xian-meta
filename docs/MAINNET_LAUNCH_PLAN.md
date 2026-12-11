# Mainnet Launch Plan

The current codebase has no active public testnet or public mainnet. The
draft CometBFT rehearsal manifest for the new network lives in `xian-configs`:

- network name: `mainnet`
- chain ID: `xian-mainnet-1`
- config path: `../xian-configs/networks/mainnet/manifest.json`

This page is still a launch checklist, not a launch announcement. Do not add
public RPC defaults, public peer sets, public snapshot URLs, or product defaults
that imply this network is live until the final gates below are closed.

Start the network at a fresh V2 genesis with approved allocations and contract
sources committed in the maintained Xian repositories. The initial state and
account authorities come from that genesis.

## Prepared Config State

`xian-configs` now owns the draft mainnet assets needed for dry-runs:

- `contracts/contracts_mainnet.json`
- `contracts/mainnet_allocations.json`
- `networks/mainnet/manifest.json`

The draft CometBFT bundle starts from one bootstrap validator in
`selection_mode = "manual"` with `max_validators = 13` and equal CometBFT
power: governance adds validators with `add_member`, which requires
`min_self_bond = 100000` and `min_total_bond = 500000` XIAN. A later switch to
`auto_top_n`/`hybrid` (one `update_policy` vote, only with a full bonded set)
ranks validators by `self_bond + total_delegated` and admits newcomers within
`max_active_set_churn = 1` and `max_new_power_bps = 2000` per rebalance.
Validators absent from 500 consecutive commits are jailed for downtime
(no slash; self-unjail after 24 hours); a chain halted by a third or more of
offline power restarts through the recovery genesis (docs-web operator
runbook, Halt Recovery). Until the set has four validators each newcomer holds
a third or more of the power: approve only candidates whose node is already
synced with its consensus key.

The ordinary local and draft mainnet bundles omit the private pool and its genesis capability. A strict mainnet must commit account policy v2 at genesis. Rehearse rejection of retired raw-key and registry-backed BN254 calls and private commands, including in previously compiled code submitted for deployment. Test that changing a runtime feature through governance cannot install a verifier or select an unreviewed pool.

## Consensus And Bootstrap Gate

The CometBFT rehearsal builds stock CometBFT 0.40.0 at upstream commit
`0880b4d378f347ab16e54ec677ff50d803f37d62`. Peer-to-peer application state
sync is disabled. Verify the source commit and archive checksum from the
release manifest against the node image's build provenance. Accept the
immutable image digest through independent release verification.
Do not swap a consensus-sensitive backend into an existing development or live
chain without a separately reviewed network upgrade.

The [account and validator security contract](COMET_ACCOUNT_SECURITY.md) defines
the opt-in hybrid account policy and ML-DSA validator requirements. Accept
those inputs and the independent bootstrap trust roots in a rehearsal before
advertising post-quantum protection for a public chain.

The mainnet manifest pins the same stock build and uses `draft-rehearsal`
status and `local_build` images.
Publish and accept the matching source train and image digests before changing
it to a finalized registry-backed manifest.

Before accepting the release, require a fresh multi-validator rehearsal from
those exact inputs. Exercise full replay from genesis and verified full
node-store snapshot bootstrap, including historical evidence from before the
snapshot checkpoint, pruning boundaries, interrupted restore and restart, and
rejection of missing or inconsistent consensus stores. Record the accepted
chain identity, genesis hash, checkpoint, archive checksum and publisher trust
material. An application-state snapshot alone is not a supported bootstrap.

Genesis must commit an evidence duration covering the seeded unbonding period
plus one day (at least 15 days for the draft 14-day mainnet policy), preserving
larger explicit settings. Governance increases raise the committed target while
the effective duration grows no faster than elapsed committed time; reductions
must not shrink it. Rehearse increases, reductions and restart/replay against
the effective block-age window as well as the duration schedule. Preserve the
evidence byte cap and conservatively retain the height history required by up
to two rooted security-checkpoint epochs, including during pruning and
full-store snapshot bootstrap. These are acceptance requirements, not a
statement that the final release gates have passed. Operator details live
in `xian-docs-web/node/configuration.md` and `node/pruning.md`.

### Fresh Malachite Release Gate

The native Malachite candidate uses the pinned
`xian-stack/release-manifest.malachite.json` recipe. Approve a fresh genesis,
the signed release with an immutable image, and its exact dependency pins
before launch. Publish the chosen chain ID, genesis digest, validator roster,
and independent snapshot trust material in the launch record. Provision a
distributed validator quorum and an archival replica before the first vote.

On independent Linux hosts, qualify the intended validator signature and
account policies, Chrony synchronization and clock-loss handling, steady
mixed-load throughput, and progress during a validator outage. Rehearse a
signer handoff and a restart from certified state, including rejection of a
standby while the active signing session is open and refusal to sign behind
the durable journal. Rehearse governed key replacement for lost signer state.

Verify a replica with both full certified replay and a successor-certified
state snapshot from the exact release. Include governed patch material,
interrupted installation, historical receipt lookup, recovery across the
retention floor, and historical evidence near the unbonding boundary. Operate
an independent archive for blocks and receipts below the advertised floor.
File the results with the accepted release and genesis commitments.

Use operational monitoring and governance for prolonged validator downtime
on Malachite. Automatic downtime penalties require an accountable
participation record. The native chain verifies included duplicate-vote
evidence. Record these engine-specific policies in the launch decision.

## Optional Shielded Pool

The draft public launch leaves private transfers off. A separate experimental genesis can bind one native XIAN escrow to a unique pool ID and the fixed MatRiCT+ n50 suite. Any production activation requires a new release decision and reviewed network transition.

- **Proof and authorization.** Validators reconstruct 50 candidate pairs from 100 distinct committed notes. They verify the lattice statement and both per-note ML-DSA-65 signatures bound to the full payment, chain and pool. Require accounting and boundary tests for native deposits, duplicate keys and serials, payout, selected inputs, wrong-network records and rollback. Retired commands and third-party tokens must have no entry point.
- **Privacy review.** The reference optimized sampler lacks a published anonymity argument covering linked receipt and spending under this composition. An independent assessment must cover public deposit openings, tagged deliveries, observable fee payers, adversarial decoys and wallet sampling. Also assess implementation timing, verifier conformance, lattice parameters and the Fiat–Shamir quantum assumptions. A working payment qualifies the software path only. [MatRiCT+ paper](https://eprint.iacr.org/2021/545)
- **Wallet recovery.** From an encrypted backup on a clean install, derive the original private keys and rediscover ML-KEM-768 deliveries using synchronized pool state. Recompute each recovered coin, check unspent serials, spend again and withdraw. Verify the browser, mobile and CLI clients, wrong-scope backups and rejected altered packets.
- **Five-validator qualification.** Require a funded deposit, private payment, clean restore, second spend and withdrawal on the explicitly enabled network. Check successful receipts, exact escrow and public balances including fees, and the same final application hash on every validator. Verify rejection on the ordinary disabled genesis separately.
- **Cost and durability.** A 50-pair private payment uses a 97,241-byte binary record before base64 and the outer signature. Benchmark actual signed envelope size, prover time and memory on a supported phone, validator cost on minimum hardware, and mixed-load throughput. Measure recovery scan time, archive growth and replay from genesis or a verified full-store snapshot. Preserve evidence at the exact release revisions.

## Optional Financial Application Gate

The optional stable protocol is not production-approved by the core node
rehearsal. Its reference oracle's chain-time receipt age does not establish
external price freshness in a stale first-after-idle block. Require acceptance,
implementation and the complete test campaign of the proposed
[Oracle Authorization V2](ORACLE_AUTHORIZATION_V2.md) design before production
price-dependent actions are enabled. In particular, choose source/signing
independence, clock uncertainty, delayed-authorization exposure and the exact
freshness guarantee explicitly. The design is not an enabled feature or a
claim of finite wall-clock settlement freshness after arbitrary suspension.

## Launch Inputs

The draft allocation has an unresolved custody blocker: `team_lock` receives
66,666,666.60 tokens (60% of supply), but the canonical bundle deploys no contract
at that name and it is not a signing account. Final genesis must use an accepted
custody account or deploy a reviewed vault with explicitly accepted owners and
quorum. Do not treat the draft allocation as spendable or launch-ready until
that choice is resolved and rehearsed.

Before final genesis, the launch owner must publish or accept:

- final allocation file and generated `contracts_mainnet.json`
- release manifest with pinned repo SHAs, image digests, and package versions
- stable non-beta release tags for every released package/repo in the launch train
- signed genesis hash and reproducible command used to generate it; the hash
  is the manifest's `genesis_sha256` (SHA-256 of the `config/genesis.json`
  that `xian node init` installs), which nodes enforce on init
- initial bootstrap validator public key and contact process
- seed nodes and persistent-peer policy
- snapshot publication policy and restore validation command
- public RPC, GraphQL, dashboard, and explorer policy
- monitoring, alerting, rollback, and emergency governance process
- operator onboarding runbook and dry-run schedule
- strict genesis privacy settings and rehearsal results for both disabled
  legacy verification paths

## Rehearsal Order

1. Generate and validate the draft mainnet genesis from `xian-configs`.
2. Package an operator bundle with a placeholder or rehearsal bootstrap seed.
3. Start a one-node rehearsal using the materialized mainnet genesis.
4. Run localnet and multi-node E2E from the exact release manifest.
5. Run a public-style test network with real seed discovery, peer churn,
   validator onboarding, snapshots, and restore drills.
6. Freeze the release candidate and repeat the rehearsal without code changes.
7. Replace the draft allocation, seed, image pins, and release manifest with
   final launch values.
8. Regenerate genesis, pin its hash as `genesis_sha256` in
   `xian-configs/networks/mainnet/manifest.json` (with `genesis_build.status`
   no longer `draft-rehearsal`, `validate-manifests.py` refuses a missing or
   stale pin), sign that hash, publish the operator bundle (it carries the pin),
   and publish the signed hash through a channel separate from the bundle.

## Required Artifacts

- `xian-configs/networks/mainnet/` manifest
- materialized genesis file and signed hash record
- validator onboarding packet
- operator runbook
- snapshot restore runbook
- public endpoint inventory
- incident response runbook
- release manifest that pins every shipping repo and package version
- for a later shielded activation, the suite review, wallet recovery evidence,
  resource measurements and pinned artifacts from the optional pool gate

## Release Hygiene Before Upversion

Do not start the stable-version bump until these checks are complete:

- all `uv.lock` files in release-participating Python repos are current
- `xian-configs/scripts/validate-manifests.py` passes
- `xian-configs/scripts/sync-mainnet-allocations.py --check` passes
- mainnet operator bundle packaging succeeds from the checked-in manifest
- `xian-stack` release manifest and node image pins are refreshed after the
  final repo commits
- packages that publish extras keep the expected dependency split, including
  compiler and native build dependencies where applicable
- docs that mention operator-visible mainnet behavior point to the new
  `xian-mainnet-1` launch plan rather than historical networks

## Guardrails

- Keep local defaults local: `http://127.0.0.1:26657` and explicit local chain
  IDs are acceptable examples.
- Use `xian-mainnet-1` only for the new current-codebase launch.
- Do not reuse historical public network identifiers for this codebase.
- Do not treat a green localnet as a public-network rehearsal unless peer
  discovery, snapshots, validator onboarding, and public endpoint policy were
  exercised.
- Keep the legacy Groth16 entry points disabled through future upgrades.
  Activate a new proof suite only through its own reviewed consensus gate.
