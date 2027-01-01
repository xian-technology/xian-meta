# Mainnet Launch Plan

The current codebase has no active public testnet or public mainnet. Malachite is
the consensus engine for fresh chains. The draft rehearsal manifest for the new
network lives in `xian-configs`:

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

The draft names one validator, with `selection_mode = "manual"`. Governance adds
others with `add_member`, which requires `min_self_bond = 100000` and
`min_total_bond = 500000` XIAN at admission. A registration costs 100,000 XIAN, which
stay staked as the first part of the own stake. A new validator therefore needs
500,000 XIAN in total, its own or partly delegated, and a little more for fees.
The 13-seat cap and equal weight of 10 apply during manual operation.
Both floors continue until exit. A delegation withdrawal or penalty can
demote an underfunded member. If the last member falls short, restore the
bond or approve a funded replacement immediately.

### First validators and foundation

The owner decided on 27 December 2026 how the network starts:

| Holder | XIAN at genesis | Rule |
| --- | --- | --- |
| up to five first validators | 500,000 each, as own stake in `validators` | a bonus, locked for 365 days. Who leaves or is voted out earlier loses it to `dao` |
| `con_foundation` | 1,000,000 | three members, two of them approve every payment |
| old addresses | their old balance | see [Rules for the old balances](#rules-for-the-old-balances) |
| `dao` | the rest of 111,111,111 | votes of the validators |

Name for the launch:

1. five operators. Each makes an account with a recovery key and an ML-DSA-65
   consensus key on its own device, and sends only the public parts
2. three foundation members, with an account each. Three people, three devices: two
   stolen keys can spend everything at once, with no waiting time. Tell them to vote against what
   they don't want: one vote for and one abstention pass after seven days
3. who manages the nameservice and who owns the DEX. `con_foundation` can be both

Put these into a file for `xian-configs/scripts/launch_people.py`. It fills every
argument of the draft, the public records and the allocation:

```json
{
  "operators": [{"account": "<64 hex>", "consensus_key": "<3,904 hex>"}],
  "foundation_members": ["<64 hex>", "<64 hex>", "<64 hex>"],
  "nameservice_manager": "con_foundation",
  "dex_owner": "con_foundation"
}
```

`reward_account` is an optional third field of an operator. The records go into a second
file, by account.

A bonus can't pay fees, and neither can the balance of `con_foundation`. Every operator
and every member needs a few XIAN of its own for the first votes, for example from
their old balance or as an amount in the allocation.

To rehearse with throwaway accounts, run `scripts/launch_rehearsal.py` in `xian-stack`.
It never changes the draft.

`genesis_powers`, `genesis_reward_keys`, `genesis_self_bonds` and
`genesis_consensus_keys` each need an entry for every operator, and
`account_registry` a public record for every operator, reward account, role and
funded account. The network starts strict (see [Strict accounts](#strict-accounts)),
but the draft has no `account_registry` yet, because only the real holders can
supply their public records. To rehearse this, copy `xian-configs` and use throwaway keys
there: the draft's validator and members are placeholders that final validation refuses.
Set the manifest status to `final` in the copy, so that
`scripts/validate-manifests.py` applies the checks of a real launch.

A later switch to
`auto_top_n`/`hybrid` (one `update_policy` vote, only with a full bonded set)
ranks validators by `self_bond + total_delegated` and admits newcomers within
`max_active_set_churn = 1` and `max_new_power_bps = 2000` per rebalance.
Approve only candidates with a synchronized node and a qualified consensus
signer. Approve an independent initial validator roster as part of the fresh
genesis, before starting the public network.

The ordinary local and draft mainnet bundles omit the private pool and its genesis capability.

### Strict accounts

The owner decided on 27 December 2026 that the public network is strict from its first
block. Every account signs with Ed25519 and ML-DSA-65 (account policy v2), and
every validator votes with an ML-DSA-65 key. No vote can relax this later. The one
exception is fixed in genesis: a listed old address may use its Ed25519 key once,
to register its new keys.

Fill in before final genesis:

- `account_registry.policy`: `{"version": 2, "transition_chi": 4096}`, with
  `"enrollment_open": true` if genesis lists addresses of the old network (see
  [Balance-only cutover](#balance-only-cutover)). `transition_chi` is the chi price of
  changing the keys of an account and of upgrading an old address. The largest of these transactions is about 44 KB. At 500 chi per XIAN
  one costs 8.192 XIAN. A new account pays nothing extra: its first transaction
  carries its keys and costs the same as every later one.
- `account_registry.records`: one public record for every operator, reward account,
  role and funded account that is not on the list below. Each holder creates it on their
  own device and sends only the public part.
- `account_registry.legacy`: the old addresses that may register their keys once.
  The snapshot tool writes this list. No address may have a record and be listed.
- `genesis_consensus_keys`: one ML-DSA-65 key for every operator.

The entry for this network in the browser and mobile wallets must say
`strictAccounts: true` next to its chain ID. Without it, a new wallet whose very
first node lies shows an address that nobody can use on this network, until an honest
node answers.

`scripts/validate-manifests.py` refuses a final genesis without the policy, with a
missing or malformed record, or with Ed25519 validators. It cannot check that
somebody holds the keys of a record, so have every holder sign a transaction
in a rehearsal with the same records.

A new user needs XIAN only for the fee of the first transaction.

Rehearse rejection of retired raw-key and registry-backed BN254 calls and private commands, including in previously compiled code submitted for deployment. Test that changing a runtime feature through governance cannot install a verifier or select an unreviewed pool.

## Consensus And Bootstrap Gate

Use the draft manifest to rehearse prepared launch inputs. It keeps
`draft-rehearsal` status and `local_build` image mode until the matching
release train and immutable image digests have been independently accepted.
An existing chain would require a separately reviewed consensus migration.

### Fresh Malachite Release Gate

Use the pinned native release recipe in `xian-stack`. Approve a fresh genesis,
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

Rehearse a protocol upgrade from the exact release: genesis with the public
schedule limits (`min_lead_blocks` 10,000, `cancel_cutoff_blocks` 1,000),
governance seeded with the matching `upgrade_lead_floor_blocks`, and the
localnet `full` suite crossing a test-only protocol. Confirm that the
release image reports `supported_protocols: [1]` and no test protocols. Confirm
that a node without the scheduled protocol stops with exit code 86, that its
supervisor restarts it into the same refusal, and that the protocol alerts
fire. Rehearse the replay floor too. A replica replays from genesis with the
release, and a restore from a certified snapshot at or above the floor
continues under the scheduled protocol. Startup must refuse state below the
release's floor with the restore instruction. The launch record lists the
floor (`replay_floor`, `null` at launch).

Rehearse the effective evidence window against the unbonding policy, including
policy changes, restart, replay, and pruning. Preserve the history and
checkpoints that let replicas and snapshots verify historical evidence.

Use operational monitoring and governance for prolonged validator downtime
on Malachite. Automatic downtime penalties require an accountable
participation record. The native chain verifies included duplicate-vote
evidence. Run the [validator participation rehearsal](VALIDATOR_PARTICIPATION.md#release-rehearsal)
and record these engine-specific policies in the launch decision.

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

### Indexed reads

Start BDS with an empty database initialized by the release node. Verify
the schema against that release (currently version 11), genesis identity,
execution policy and native block continuity before opening indexed reads.
Keep PostGraphile private. Table creation alone is insufficient.

The public proxy must return HTTP 503 unless a fresh probe of the same
database and node confirms a synced RPC, healthy worker and database,
no alerts, `index_ready` true and identical RPC, application and indexed
heights. Check signed `index_height_delta` as well as lag to detect an
index ahead of the chain. Close access on probe expiry, failure or
regression. Rehearse outage, lag and automatic recovery before enabling
the route. Use the stack image's gated listener, pin the accepted genesis with
`POSTGRAPHILE_GENESIS_SHA256` and disable stale HTTP caching.
Check `/readyz` and record the results of `xian-stack/scripts/rehearse-graphql.py`
against the candidate image. Repeat the outage checks through the actual
ingress before exposing it.

### Balance-only cutover

Use fresh contracts and initial authorities. Carry over only accepted XIAN
and USDC balances. Exclude old contract code, approvals, transaction nonces,
governance records and pending actions. Reconcile contract-held funds,
escrow and pending bridge obligations separately before assigning balances.

Record the source chain, finalized height, block and state commitments,
asset identifiers, precision and independently verified totals. Reconcile
each holder against the generated state, including any approved address
mapping, and rehearse a spend under the strict account policy. A registry entry
alone does not demonstrate control by the intended recipient.

#### Rules for the old balances

The owner decided on 27 December 2026 that old addresses stay valid. Genesis lists them,
and each holder registers new keys once, signed with the old key. The rules:

| Old balance | Genesis |
| --- | --- |
| 10 XIAN or more | the same balance, and the address is listed |
| less than 10 XIAN, at least 1 USDC | exactly 10 XIAN, and the address is listed |
| less than 10 XIAN and less than 1 USDC | no balance, no USDC, not listed |

Everything comes out of the share of `dao`, so the supply stays 111,111,111 XIAN, and what
small addresses lose stays there. Only XIAN and USDC move. Other tokens, NFTs and names of
the old network do not. The upgrade costs 8.192 XIAN at 500 chi per XIAN. If the
chi rate or `transition_chi` changes, check that 10 XIAN still covers it. The tool
refuses a minimum that does not.

Tell the holders these rules, the time of the snapshot and the window of one year
**before the snapshot is final**. They can still collect small amounts on one address,
and withdraw from exchanges, pools and contracts. The site of the old DEX stays online
until the last height, because people need it to withdraw from the pools. The page for them is
`xian-docs-web/concepts/move-old-xian.md`.

#### Announce the last height

1. Publish these rules, the last height and its expected time, long enough before. Say
   that everything on the old network after that height counts for nothing.
2. Stop the old bridge. Finish all of its open transfers. An export doesn't show
   which transfers are open, so check them in the bridge's own records.
3. Compare wrapped XIAN on Solana with the XIAN of the bridge's Xian address, and
   the USDC recorded on the old network with the USDC of the bridge's wallet. The first
   must not exceed the second in either case.

#### Export the old state

Do this on two nodes that different people run. The commands are for a node of the
`xian-abci` release with `src/xian/tools/export_state.py` and the data folder
`~/.cometbft`. Below, `H` is the last height.

1. Before the network reaches `H`, let the node refuse the block after it. Add two
   lines at the start of `finalize_block` in `src/xian/methods/finalize_block.py`, then
   restart the application and CometBFT:

   ```python
   if req.height > H:
       raise RuntimeError("last height reached")
   ```

   The node then ends with the complete state after block `H`. Stopping by hand at
   the right moment does not work: the node writes the height before the state.
2. Wait until the log shows the error. Stop both processes, but no others:

   ```bash
   pm2 stop cometbft xian
   ```

3. Copy the state and work only on the copy. The tool looks for it in the home folder:

   ```bash
   mkdir -p ~/export/home/.cometbft
   cp -a ~/.cometbft/xian ~/export/home/.cometbft/
   cat ~/export/home/.cometbft/xian/__latest_block.json   # height must be H
   HOME=~/export/home "$(which python)" src/xian/tools/export_state.py --output-path ~/export
   sha256sum ~/export/exported_state.json
   ```

   Don't pass a key to the tool. The export needs no signature.
4. Save block `H + 1` from any node that runs on. Its header names the state after
   block `H`, so it proves the height of the export:

   ```bash
   curl -s "http://<node>:26657/block?height=<H + 1>" > next-block.json
   ```

5. Build the snapshot. The old name of the USDC contract is required:

   ```bash
   python scripts/old_chain_snapshot.py --export exported_state.json \
     --next-block next-block.json --usdc-contract <name> --output-dir snapshot
   ```

6. Retain each snapshot with its report and `snapshot.sha256.json`. Compare
   the two nodes. `snapshot.json` must be the same file, and `state_sha256` in
   both reports the same value. The SHA-256 of the exports themselves can differ,
   because the tool writes the nonces in the order in which it finds them. If the
   state differs, find out why before you go on.

#### Build the allocation

1. Read `snapshot_report.json`. It lists the balances of contracts, the deposits that
   went back to the old validators, active streams, negative balances and the
   difference between the old supply and 111,111,111. Explain each of them.
2. Run `xian-configs/scripts/cutover_allocations.py` with `snapshot.json`, the public
   records, `--bridge-address` and `--wrapped-supply`. It makes the
   allocations, the list, the USDC balances and a report. Keep all four files
   with `cutover.sha256.json` in a fresh directory. Use the approved original
   shares for each run. Regenerate genesis and operator bundles from scratch.
3. Read the report. `not_carried` names contracts and addresses nobody can sign for, and
   `ignored` counts the small ones. Have a second person independently repeat
   both tools and compare hashes of the outputs from identical inputs.
4. Publish the snapshot, allocations and hashes. Give holders time to check
   their balances **before** genesis is final. Regenerate all outputs for any correction.
5. In `xian-configs`, set `CUTOVER_DIR` to the reviewed output directory.
   Install and check the complete set. If `.xian-launch-write` remains,
   check whether a writer is running and preserve interrupted files for
   inspection. Rebuild in a fresh directory from the approved originals.

   ```bash
   python scripts/sync-mainnet-allocations.py --cutover-dir "$CUTOVER_DIR"
   python scripts/sync-mainnet-allocations.py --check --cutover-dir "$CUTOVER_DIR"
   python scripts/validate-manifests.py
   ```

6. Right before genesis, compare the USDC of the bridge's wallet again.

Rehearse the whole path with the final files and throwaway old keys: upgrade, spend, restart,
replica from a snapshot, closing.

#### Close the upgrade after one year

The owner decided on 27 December 2026 that the upgrade stays open for one year after
launch. Fill in at launch:

- opens: genesis, on `<date>`
- the validators vote on the closing on: `<date + 1 year>`
- every operator of a Telegram bot has run `/accounts upgrade` by: `<some weeks before the closing>`

The bot holds the old keys of its users. It upgrades somebody who sends something, but
whoever does not use the bot during the year would lose the balance at the closing.
`/accounts upgrade` upgrades listed addresses. On a paid network at 500 chi per XIAN,
each address pays 8.192 XIAN from its own balance. Verify the current rate before the
upgrade. The bot reports how many addresses it upgraded and how many remain. Repeat the
command until the second number is 0 or every remaining case is explained in the bot's log.
The validators vote only after every bot operator has confirmed this.

Release `xian-tech-py` with the new account policy before a bot runs on this network.
With an older version the bot refuses the policy and gives out no addresses.

The node never closes it on its own. Every validator installs this state patch in
`config/state-patches/`, and governance approves its hash:

```json
{
  "version": 1,
  "patch_id": "close-upgrade",
  "chain_id": "xian-mainnet-1",
  "activation_height": 0,
  "changes": [
    {
      "key": "_accounts.policy",
      "value": {"version": 2, "transition_chi": 4096, "enrollment_open": false}
    }
  ]
}
```

Set the height, and take `transition_chi` from the chain. No patch can open the upgrade
again or remove the field. Balances stay at their addresses, visible, but their holders can't
move them any more. Until the closing, somebody who breaks Ed25519 could take over listed
addresses that have not upgraded. If that becomes real, the validators
can close early with an emergency patch.

#### Balances of old contracts

The owner decided on 27 December 2026: XIAN and USDC that are still in a pool or another contract at
the last height go to `dao`. Nobody calculates shares. The announcement must say so, so
that people withdraw in time. `contracts` in the report names each contract with its
amount. Somebody who was late can ask the validators, who can pay with a
`dao_payout` vote.

USDC in contracts can't go anywhere before the new network has a USDC contract. When it
exists and pays the holders in `usdc_balances.json`, pay the sum
of the contracts to `dao` in the same step. `dao_payout` works for any token, so the validators
can pay latecomers in USDC too.

#### Still open

| Question | What it needs |
| --- | --- |
| What happens to unclaimed funds | The validators decide after the closing. Until then the funds don't move. Moving them needs another state patch. |
| USDC on the new network | Which contract, who holds the backing and who may mint. `usdc_balances.json` is ready, but nothing pays it. Holders have to know this before the snapshot. |

A USDC-only holder can pass the node's custody check without a record or a listing,
because that check scans XIAN balances. The tool lists them, so use its output unchanged.

The draft allocation format covers XIAN only. Before funding USDC, approve
the token contract, backing and redemption path. The bridge takes deposits from
Xian on a strict network only with `XIAN_ACCOUNT_POLICY_VERSION=2` on the API and
every worker. Each deposit address is a new account without a registration.
Rehearse sweep, burn and refund. Verify redemption and reconcile supply with
reserves before opening this route.

### The treasury

The owner decided on 27 December 2026 that a DAO holds the 66,666,666.60 XIAN
that the draft once gave to `team_lock`, a name without a contract. They now belong
to the genesis contract `dao`, which also pays the first validators, the foundation and the
old addresses. In the draft, without old addresses, it holds 109,611,111 XIAN.

Only validators can spend from `dao`, with a `dao_payout` vote. The vote needs 4/5 of the
voting power. The owner decided on 27 December 2026 that every payout then waits seven
days. Until it has run, the validators of that vote can cancel it with as much power
as rejecting it would have taken, which is two of five equal validators. So four stolen
keys can't empty the treasury before somebody can react, if somebody watches: check for
waiting payouts every day (`TreasuryPayout` events). A state patch can
still change the balance without this wait, but every operator has to install its file.

`con_foundation` runs the same contract as every DAO of `con_dao_factory`. To give it more
than its first million, use the steps below from step 2 on. If the validators vote a fee
share for the foundation (`reward_change`), it arrives at `con_foundation` in every block.

To hand a part to a separate DAO later:

1. Create the DAO with `con_dao_factory` and check its members and rules on the chain.
2. A validator proposes `dao_payout` with
   `{"contract_name": "currency", "amount": ..., "to": "con_<name of the DAO>"}`.
   Start with a small amount. After seven days, anyone calls `dao.pay`.
   The vote does not check whether the recipient exists: XIAN sent to a wrong name is lost, or belongs to whoever deploys that name.
3. The other validators check amount and recipient, and vote.
4. Let the DAO pay something out before you send the rest. From then on, its members
   decide, and validators can no longer stop a payment by vote.

`scripts/validate-manifests.py` refuses a final genesis that gives XIAN to a name
without a contract, or to an account without a key record.

### Nameservice, DEX and DAO

Genesis deploys `con_nameservice`, `con_name_auctions`, `con_name_offers`, `con_pairs`, `con_dex`, `con_dex_helper`,
`con_dao_power` and `con_dao_factory`. Otherwise the first account to deploy a
contract under these names would own them, and the wallets rely on them.
Trading pools need real tokens and open after launch. The registry allows auctions and offers
from the start; its manager can stop new ones with `set_contract_allowlist`.

The draft names a placeholder for both roles below. Decide before final genesis:

- who manages the nameservice and receives its payments. The manager can hand
  the role over later with `set_manager`, which the new manager accepts.
- whether registration is open at launch. The draft keeps it closed until the
  manager opens it. A name costs 500 XIAN per year or 10,000 XIAN forever,
  decided on 2026-12-30. The manager can change both prices later.
- who owns the DEX. This account registers LP tokens and receives the protocol
  fees. It can hand the DEX over later with `change_owner`, which the new owner
  accepts. Prefer an account or contract that needs several people to approve.
- how long voting tokens stay locked after a DAO member unlocks them. The draft
  says three days. It applies to every DAO, and no function can change it.

The DAO contracts have no owner. Only a state patch that the validators approve can
fix or replace them later. The owner decided on 27 December 2026 to launch them without
an independent audit. The DAO site and the docs must tell users both.

Only the current holder can hand a role over. If its key is lost, the account's
recovery key has to restore access, so test that before launch.

Run `python3 scripts/sync-product-contracts.py --check` in `xian-configs` to see
whether genesis has the current contract sources.

### What is hard or impossible to change later

A state patch can rewrite most contract state and source. In the draft it needs
every validator, so treat everything below as final and decide it before genesis.

| Decision | Draft | Who can change it after launch |
| --- | --- | --- |
| Chain ID, genesis time | `xian-mainnet-1` | nobody, only a new chain |
| Signatures | strict: Ed25519 and ML-DSA-65 for accounts, ML-DSA-65 for validators | nobody, only a new chain |
| Which old addresses can upgrade | the list in genesis | nobody. A state patch can close the upgrade for all, never open it again |
| Price of changing keys or upgrading an old address | 4,096 chi, or 8.192 XIAN at 500 chi per XIAN | a vote on `chi_cost` changes the XIAN price; a state patch changes the chi number |
| Notice for an upgrade, last moment to cancel it | 10,000 and 1,000 blocks | nobody, the node refuses it even in a patch |
| Block size | 8 MiB, from genesis and the node | a release that all validators install at once |
| Approval threshold of `governance` | every validator (1/1) | a state patch, so again every validator |
| Delay of a protocol upgrade | 1,209,600 blocks, 86,400 in an emergency | a state patch |
| Names, sources and constants of the genesis contracts | as in the bundle | a state patch |
| Supply and allocation | 111,111,111 XIAN, no function mints | a state patch |

**Decide the approval threshold.** It must be above two thirds, and the emergency
threshold must not be lower: `scripts/validate-manifests.py` refuses anything else,
because an approved change can rewrite any state. `launch_people.py` writes 4/5 for both
into the draft, so change that script if the decision is another one. With 1/1, one lost key or one validator that is
away blocks every state patch, protocol upgrade and cancellation until the others
vote it out with `remove_member`. That vote needs 4/5 of the voting power, which with
four equal validators or fewer means all of them, the missing one included. Launch with
at least five. The contract's own default for `governance` is 4/5 too. An emergency
upgrade then still takes about a day, so rehearse what the validators do when a
fault cannot wait that long: stop together, and restart on a fixed release.

**Separate the roles.** Give each operator and each foundation member an account of its
own, and write down who holds it, where its recovery key is and who replaces the person.
Two foundation members can replace the third with one proposal, but only while
both still have their keys.

**Accounts outside the chain.** Losing one stops releases or lets a stranger publish
them. Name two owners for each, turn on a second factor and test the recovery:

- the GitHub organization. Deployments accept only images signed by its release
  workflow, so a new organization needs a new trusted identity on every host
- the TUF and SLH-DSA keys that approve a release for the hosts
- the PyPI and npm publishers, and every store the wallets are published in
- the signing key of the Android app. Without it, no update installs over the app
- the domain, its DNS and the hosting of the sites and public endpoints

### Approvals

Before final genesis, the launch owner must publish or accept:

- the thresholds and delays of `governance`
- the holder and the replacement of every role and external account
- the five operators and the three foundation members, with their public records
- nameservice manager and opening, and the owner of the DEX
- the unlock period of voting tokens
- final allocation file and generated `contracts_mainnet.json`
- release manifest with pinned repo SHAs, image digests, and package versions
- stable non-beta release tags for every released package/repo in the launch train
- signed genesis hash and reproducible command used to generate it. The hash
  is the manifest's `genesis_sha256`, the SHA-256 of the exact genesis bytes
  that `xian node malachite prepare` verifies and installs
- initial validator roster, consensus keys, and operator contact process
- seed nodes and persistent-peer policy
- snapshot publication policy and restore validation command
- public RPC, GraphQL, dashboard, and explorer policy
- monitoring, alerting, rollback, and emergency governance process
- operator onboarding runbook and dry-run schedule
- the public record of every genesis account, confirmed by its holder, and
  `transition_chi`
- the last height of the old network, the snapshot, its report, both checks of the bridge, and the date on which the validators
  vote to close the upgrade
- rehearsal results for both disabled legacy verification paths

## Rehearsal Order

1. Generate and validate the draft mainnet genesis from `xian-configs`.
2. Package an operator bundle using rehearsal validator keys and peer addresses.
3. Start a one-node rehearsal using the materialized mainnet genesis.
4. Run localnet and multi-node E2E from the exact release manifest.
5. Run a public-style test network with real seed discovery, peer churn,
   validator onboarding, snapshots, and restore drills.
6. Freeze the release candidate and repeat the rehearsal without code changes.
7. Replace the draft allocation, validator roster, peer settings, and release pins with
   final launch values.
8. Regenerate genesis, pin its hash as `genesis_sha256` in
   `xian-configs/networks/mainnet/manifest.json`, sign that hash, publish the
   operator bundle with the pin, and publish the signed hash through a channel
   separate from the bundle. Finalized manifests require a valid genesis pin.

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
