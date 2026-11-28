# Mainnet Launch Plan

The current codebase has no active public testnet or public mainnet. A draft
mainnet rehearsal manifest now exists in `xian-configs` for the new network:

- network name: `mainnet`
- chain ID: `xian-mainnet-1`
- config path: `../xian-configs/networks/mainnet/manifest.json`

This page is still a launch checklist, not a launch announcement. Do not add
public RPC defaults, public peer sets, public snapshot URLs, or product defaults
that imply this network is live until the final gates below are closed.

## Prepared Config State

`xian-configs` now owns the draft mainnet assets needed for dry-runs:

- `contracts/contracts_mainnet.json`
- `contracts/mainnet_allocations.json`
- `networks/mainnet/manifest.json`
- `networks/mainnet/privacy/artifacts.json`

The draft bundle starts from one bootstrap validator in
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

The earlier rehearsal manifest enables `zk` and has an empty privacy artifact
catalog. A fresh strict mainnet must set `zk` to false and commit account
policy v2 at genesis. Rehearse a contract call to each legacy verifier,
`zk.verify_groth16` (registered key) and `zk.verify_groth16_bn254` (caller
supplies the key). Both must reject, including from an existing contract or
after an attempt to re-enable the feature. An empty catalog alone leaves the
raw-key path open on a legacy network.

## Consensus And Bootstrap Gate

The fresh-chain stack builds upstream CometBFT 0.40.0 at commit
`0880b4d378f347ab16e54ec677ff50d803f37d62` and pins the 2 ms ABCI socket
flush patch in its build recipe. Peer-to-peer application state sync remains
disabled. Reproduce the upstream archive checksum and exact patch digest with
the matching Xian application. Accept the immutable image digest through
independent release verification.
Do not swap a consensus-sensitive backend into an existing development or live
chain without a separately reviewed network upgrade.

The [account and validator security contract](COMET_ACCOUNT_SECURITY.md) defines
the opt-in hybrid account policy and ML-DSA validator requirements. Accept
those inputs and the independent bootstrap trust roots in a rehearsal before
advertising post-quantum protection for a public chain.

The mainnet manifest still describes the earlier stock rehearsal and uses
`draft-rehearsal` status and `local_build` images.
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

## Optional Shielded Pool

Public transfers and consensus can launch with shielding disabled. The proposed
hash-based pool is for native XIAN. Activation requires a separate governance decision, suite ID,
state namespace and committed activation height. Legacy Groth16 stays
disabled at and after strict activation. Replay earlier blocks with the
execution rules committed for their height. Require the following evidence
before accepting deposits into a new pool.

- **Native XIAN only.** The pool holds the chain's native `currency` balance.
  Deposits debit it and withdrawals pay from it. Private transfers conserve
  integer units of this same balance, including change. Bind the chain, pool,
  denomination and suite into the statement. The wallet and transaction
  interface take no token selector. Test that another token cannot enter the
  pool, redeem its backing or reuse a proof from another namespace.
- **Proof and pool.** `xian-contracting` (including `xian-zk`) and
  `xian-contracts` publish the exact statement, hash and transcript, masking
  rules, parameters and verification vectors. Independent review must establish
  witness hiding and justify the claimed quantum soundness level for those
  parameters. Test spend authority, amount ranges, native XIAN conservation,
  commitment membership, nullifier uniqueness and binding to the intended outputs.
- **Wallet and SDKs.** `xian-zk`, `xian-py`, `xian-js` and wallet maintainers
  specify typed, versioned recipient, delivery and backup formats with separate
  spending and viewing authority. Pin the ML-KEM parameters, key derivation and
  authenticated encryption for note delivery. Bind suite, chain, pool and
  output to the encrypted note. From a clean install, restore an encrypted,
  authenticated backup and rediscover and decrypt a delivered note. Check its
  commitment and membership path against a finalized root, then spend it and
  verify the receipt. Test corrupted data, wrong scope and attempts to spend
  with a viewing key.
  [Wallet recovery model](SHIELDED_WALLET_RECOVERY_MODEL.md) · [ML-KEM standard](https://csrc.nist.gov/pubs/fips/203/final)
- **Validator execution.** `xian-contracting`, `xian-abci` and `xian-stack`
  commit a deterministic encoding, verifier charges in chi and per-transaction
  and per-block limits on proof work and replicated bytes, including encrypted
  notes. Bound decoding and memory before expensive verification. Exercise
  invalid and maximum-sized inputs, mixed public and shielded load, replay
  and snapshot restore. Validators on supported architectures must reproduce
  verdicts, charges and state roots.
- **Qualification.** Wallet maintainers and `xian-stack` set acceptance
  budgets before trials. Record prover latency, peak memory and restore-to-spend
  time on physical supported phones. On minimum validator hardware measure
  verification time, memory, finalized throughput, block bytes and stored bytes
  per spend. `xian-configs` pins the reviewed suite, artifacts, limits and
  activation decision in the network manifest. Validators and wallets reject
  unknown or retired suites for new actions.

For a funded legacy pool, rehearse voluntary withdrawal and public balance
reconciliation while its verifier and spending authority are still trusted.
If either has already failed, freeze legacy claims. Releasing backing then
requires an independently authenticated basis for ownership and unspent
amounts and an explicit reconciliation decision. A commitment-root snapshot
or a fresh proof from the broken verifier cannot establish a redemption claim.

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
  compile/zk/native extras where applicable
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
