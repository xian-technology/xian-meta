# Validator runtime and Python developer experience

Keep Python a first-class language for writing contracts, testing, simulation,
deployment, the SDK and operator tools. Move responsibility for deciding and
persisting a block into Rust in independently verifiable steps. The long-term
goal is a validator that can follow the chain, propose, execute, commit and
recover without a Python interpreter. Five Linux guests have exercised this
path with both genesis profiles. The current signed deployment still uses
the integrated image and its Python application.

This plan links the [single engine](XIAN_SINGLE_ENGINE_PLAN.md) and
[throughput](TRANSACTION_THROUGHPUT_OPTIMIZATION_PLAN.md) work. It does not
change any execution revision, resource limit, fee, block interval or launch
default. Each phase has a separate acceptance decision.

## Phase 1 — Receipt memory and transport

Start with the existing serial executor and private protobuf protocol.
`xian-contracting` already executes transactions and produces receipt bytes
in Rust. Preserve these bytes as they cross the Python binding. In
`xian-abci`, minimize duplicate representations during result assembly and
send large finalization replies incrementally with backpressure. Keep the
existing frame length and field order. The receiver must validate the full
reply before publishing anything. Bound intermediate copies in the Rust
receiver and journal path. A partial exchange invalidates the connection.

Use the current sibling builds and the `xian-stack` local network tooling.
Compare both processes' peak resident memory with the same signed workload.
Record payload size, finalization and publication latency, journal growth
and the exact measurement window. Include ordinary transfers, mixed success
and failure, large results and events, validator or parameter updates and
empty blocks. Check repeated blocks, slow readers and interruption during
a reply. Compare ordered receipt bytes, fees, balances, nonces, events,
validator updates, app hashes and replay of archived decisions. Include a
five-validator agreement and recovery run. A lower sender peak alone says
nothing about disk retention or sustained capacity on deployment hardware.

### Local qualification on 20 December 2026

The first implementation is in `xian-contracting` at `8ef4c6de` and
`xian-abci` at `01805fba`. Compact VM results release redundant values after
encoding. The application assembles receipts once and drains the connection
every 64 KiB. Rust shares the input frame during decoding and releases the
reconstructed decision after comparing it with the archive.

On one arm64 Mac, each live trial ran a single validator through three
blocks of 1,000 paid calls returning 100,000 ASCII characters each. Restore
trials used the same signed 12-block archive from the original build.
The table gives median whole-process peak RSS in MiB across three fresh
processes per build and scenario. The two processes can peak at different
times. The baselines were `a89abe5a` and `3df6950c`, respectively.

| Scenario | Application before | Application after | Rust node before | Rust node after |
| --- | ---: | ---: | ---: | ---: |
| Live | 770 | 281 | 1,015 | 784 |
| Restore | 769 | 279 | 1,449 | 1,310 |

All six measured restores matched the archive. Two additional restores
compared the complete private replies, including the length prefixes.
All 12 pairs matched in length and SHA-256 digest. The three largest
replies were about 101.34 MB each. In a separate five-validator
rehearsal, one application disconnected after the first 64 KiB of a reply.
The other four advanced. After restart all five agreed on the block and
application hashes, receipts and test balances. The write applied once.
A later rejected write left the contract counter unchanged.

The final journal file sizes were unchanged in both comparisons. Before
setting hardware requirements, measure sustained disk growth, concurrent
RPC and index traffic, and recovery on independent machines. The Rust node
still holds a complete frame and stores the full canonical decision.

## Phase 2 — Rust ownership of the block lifecycle

Keep the versioned application boundary while porting one responsibility at
a time. Start with immutable admission facts and batch inputs. Validate live
policy, authority, nonce order and balances against the correct parent on
each use. Move proposal checks, block orchestration, system work, nonce
staging, root preparation and commit coordination behind a block-level Rust
API. Keep the shared VM as the sole execution engine.

Give the pending state one owner. Finalize stages a result, Commit makes it
durable and publication exposes it to clients. On cancellation, complete
worker cleanup before rollback or closing storage. Reopen at each crash
boundary and check replay, including failed commits and duplicate requests.
Run the old and new orchestration on identical inputs with independent
stores. Require exact agreement before switching ownership. Keep a tested
rollback path for each step.

### Local qualification on 20 December 2026

The Phase 2 implementation pairs `xian-contracting` at `98ab6c4e` with
`xian-abci` at `aeb6e717`. The native session controls the order of system
work around transaction execution, captures admitted nonces, owns detached
writes and coordinates the atomic commit. Rust also selects proposals,
checks nonce order, prepares execution batches and stages state roots from
the native overlay. Python supplies the live chain policy and authority
checks, application-specific system services, protobuf responses, worker
scheduling and publication notifications. Validators still require Python.

The Phase 1 pair (`8ef4c6de` and `01805fba`) and Phase 2 produced matching
transcripts on eight independent stores per build. The comparison covered
144 blocks, 864 prepared proposal checks, 834 receipts, 404 events, four
validator updates and 24 injected failed commits. It compared committed
key and value digests, reconstructed roots, queries and serialized replies.
Six further blocks of 1,000 transfers each matched with the admission cache
enabled and disabled. All 12 framed replies matched on a large checkpoint
restore. These checks cover the exercised inputs and storage boundaries.

The same local database reopened across both upgrade and rollback after
forced exits. In a separate five-validator rehearsal one validator lost
its finalization connection, caught up on Phase 1, then rejoined on Phase 2.
All five agreed through the final checkpoint. That rehearsal allowed
compatibility adapters for older bindings. Current Python-hosted nodes
require native proposal decoding and selection, batch admission, executor
input preparation, block sessions and state-root staging. Startup checks
the binding API independently of the policy revisions and refuses an
incomplete build before initializing execution state.
Keep the tested source pairs together for release qualification and repeat
recovery on independent hosts before deployment.

## Phase 3 — Validators without Python

Qualify a Rust-only validating process against the same chain, protocol
and recovery corpus. Evaluate combining processes separately, after measuring
the cost of the boundary. Connect `xian-py`, `xian-cli`, the local contract
client and browser tools through stable bindings or RPC. Keep existing
Python contract syntax and the same compiler, execution semantics, error
reporting and simulation results. Indexing, dashboards and automation may
run separately. Their availability must not determine block validity.

Before deployment, repeat the [launch qualification](MAINNET_LAUNCH_PLAN.md)
with the pinned stack, representative index and RPC traffic, independent
hosts and the supported architectures. Treat parallel execution and changes
to storage retention or consensus rules as separate decisions.

### First Phase 3 checkpoint test on 20 December 2026

The opt-in source pair is `xian-contracting` at `6f93b273` and `xian-abci`
at `7f5d55f5`. The [native replay application](https://github.com/xian-technology/xian-abci/tree/7f5d55f5/native-app)
uses the same Rust engine, compiler and storage. The existing Python
application validates and installs genesis in a disposable home. From
that point the restore runs entirely in Rust. Malachite checks certificates
and compares each reconstructed decision with the archive before commit.
No launch defaults or release pins changed.

The paid and free metered proposal runs matched all 52 finalized replies
from the Phase 2 corpus, including 118 receipts, 166 events and two validator
updates. Python reopened the two native stores with matching queries and
committed record digests. Two more archives came from local networks with
one and five validators, all running the existing application. On each
restore the native application was killed mid-reply, then after a durable
commit before its acknowledgement reached the node. Both resumed to the
trusted checkpoint and accepted another restore at that point.

For the 12-block single-validator archive with three blocks of 1,000 calls
returning 100,000 characters, median peak application RSS was 280 MiB on
the existing path and 134 MiB on native replay. The Malachite process
peaked at about 1,310 MiB in both cases. These are separate process peaks
over three fresh restores per path on one arm64 Mac. Native replay starts
from a seeded store. Its measurements exclude Python fixture creation.

### Strict hybrid replay on 20 December 2026

Use `xian-contracting` at `3bc78817` with `xian-abci` at `fe2dda90`.
The [replay checks](https://github.com/xian-technology/xian-abci/tree/fe2dda90/native-app)
now cover strict compact calls, creation, rotation and recovery. The version
1 compatibility test also covers legacy enrollment. The native host checks
authority against the committed parent and uses the existing VM transition
executor. An admitted transition blocks further calls from that sender in
the same block, including when the account cannot pay for the change.

The frozen paid, free and strict histories matched all 1,143 reply frames
and 768 proposal decisions, including 315 refusals. All 62 committed roots
and 11,849 stored rows compared across heights matched. Separate signed
lifecycle tests compared ten more blocks on independent stores. Python
reopened each final native store and compared its contents.

Five local validators running the existing application agreed on receipts
and block hashes for funding, creation, rotation, recovery and transfers.
The submitting node rejected the old key after each change and accepted
the new key at the same nonce. Native restore stopped twice at rotation,
first partway through the finalize reply and then after the durable commit
before acknowledgement. It resumed to the trusted height-15 checkpoint
and verified a repeated restore. All five validators ran on one host.

### Governed patch replay on 20 December 2026

The [native replay host](https://github.com/xian-technology/xian-abci/tree/0490a197/native-app)
at `0490a197` uses `xian-contracting` at `98c897ab`. Rust loads local
bundles, compiles replacement source, checks approvals, stages ordered
changes and records execution hashes before calculating the state root.
Two signed test histories compared 12 committed blocks and three refused
finalizations with Python. The earlier 62-block corpus still matched.

Five strict validators on one host ran the existing Python application.
Normal and emergency proposals changed the same value at height 40. All
five agreed on both execution hashes and 17 transaction receipts. The next
call used the new code and fee minimum. With the resulting certified
archive, missing and mismatched bundles stopped Rust at activation. After
installing the correct files, the restore survived interruption during
finalization and after durable commit before acknowledgement. Independent
restores agreed on the height-43 checkpoint and all 320 stored rows.

### Source comments and rejected batches on 20 December 2026

The node and replay host at `4f5fa493` require a JSON string when a source
change supplies `comment`. Omitting it still means empty text. This keeps
object field order out of the generated IR comment. The governance UI at
`89daf95` enforces the same rule and requires a fresh hash after a pasted
bundle changes. Preserve the approved files for replay.

The [native replay host](https://github.com/xian-technology/xian-abci/tree/82218072/native-app)
at `82218072` with `xian-contracting` at `98c897ab` rejects a proposal at its
first admission failure. When sent directly to FinalizeBlock, a refused
transaction gets an error receipt and consumes no nonce, fee or block
budget. Valid neighbors execute in order. Admitted calls that fail during
execution still consume their nonce.

Direct tests compared 72 blocks across paid, free, strict and governance
histories. All 1,274 response frames, 695 receipts and 72 state roots
matched Python, including 47 batches rejected during proposal checks.
The earlier 62-block corpus also matched. These tests deliberately bypassed
proposal acceptance for direct finalization.

Five local validators running the Python application agreed on 17 receipts
with a plain-text source patch and a fee change at height 40. Native replay
of the fresh archive and the earlier archive recovered from interruptions
during finalization and after durable commit. Both reached their respective
height-43 checkpoints and matched Python on all 320 stored rows per archive.

### Native genesis on 20 December 2026

The [native replay application](https://github.com/xian-technology/xian-abci/tree/a53b9c0b/native-app)
at `a53b9c0b` with `xian-contracting` at `98c897ab` can start from an empty
store. Malachite sends InitChain and Rust verifies the staged state before
committing it together with the height-zero marker. Python remains the
reference for differential tests and the application on live validators.

Thirteen fresh configurations matched Python across 78 application frames,
14,434 stored rows checked twice and 26 rebuilt roots. The largest added
12,000 synthetic balances. The local builder at `e6555c0d` supplies the
declared validator powers and reward recipients to the standard contract.
A redirected recipient changed one state row and the root. The first paid
block matched Python including its validator reward destinations.

Five local validators produced a fresh certified history. Rust restored
that archive and the previous one from genesis. An interrupted InitChain
request left zero rows. A lost acknowledgement left all 214 genesis rows
and retry succeeded. Both restores reached their respective height-43
checkpoints and matched Python on all 320 rows. A separate run used only
the Rust application and Malachite for initialization, replay and restart.
The 62-block and 72-block comparison suites passed from fresh stores.

### Native transaction admission and proposal construction on 20 December 2026

The [native application](https://github.com/xian-technology/xian-abci/tree/ef803494/native-app)
at `ef803494` with `xian-contracting` at `d4593c68` handles CheckTx,
RecheckBatch and PrepareProposal. The Python and native hosts share Rust
ordering for adjacent compact spends. The private `serve` command accepts a
consensus connection and an admission connection. A single application
thread owns the VM and reads the committed parent until CommitBlock.

Across seven histories and 134 blocks, all 13,745 replies matched Python
byte for byte in each of two runs. One restarted the native application
every block. The other kept a session open for each history. Each run
included 8,316 individual checks, 597 batch rechecks and 2,415 proposal
selections. Separate tests verified fee reservation boundaries and parent
visibility across funding, enrollment, rotation, account creation and a
governed fee change.

Five local validators ran Malachite and the Rust application with no Python
application process. One stopped at height 18 and rejoined after four blocks.
All five agreed on the checkpoint at height 22, applied the source and fee
changes at height 40 and agreed on all 17 receipts. The old fee was rejected
and the new fee succeeded at the same nonce. All 320 stored rows matched at
height 43, including independent Python and Rust restores from the certified
archive. Python ran the test driver on the same host. Deployment defaults
are unchanged.

### Native reads and simulation on 20 December 2026

The private application in `xian-abci` at `42f81fa4` uses `xian-contracting`
at `ba6683a7` for isolated contract views and simulation. Malachite can open
a one-request read connection before or alongside consensus. Only committed
state is visible. A simulation pins one parent across all fee estimates and
starts each trial on a fresh VM view. Ordinary queries still share the
application thread with consensus. Slow simulations occupy a worker slot
until they finish, even if the caller times out.

The native client and Python reference returned 10,217 identical framed
replies across the history and pagination tests. These included 3,240
unchanged reads between finalization and commit. Two performance responses
matched after checking and removing the process ID and timestamp. A separate
446 simulations matched byte for byte. All 28 signed transfers funded with
the estimate succeeded. One chi less failed in each corresponding history.

Five local validators ran Rust consensus and application processes. One
rejoined after missing four blocks. Both simulation encodings predicted a
change from 2 to 3 at 250 chi before the source and fee changes at height
40 and from 80 to 90 at 5,000 chi afterwards. The simulated calls left
state and nonce unchanged. The real call returned 90 and used 5,000 chi.
All five agreed on 17 receipts and all 320 stored rows at height 43.
Independent Rust and Python restores matched the certified archive.
Python ran the driver on the same host. Deployment defaults are unchanged.

### Optional native XIAN pool on 20 December 2026

The private application in `xian-abci` at `06c9d336` uses the existing
`xian-contracting` verifier at `ba6683a7`. The MatRiCT profile starts with
strict accounts, paid metering, ML-DSA-65 validators, pinned programs and
an empty ledger. A restart checks the original pool identity. The retired
BN254 feature remains unavailable. Default chains still start with the
private pool disabled.

Five local validators ran Rust consensus and application processes. The
current JavaScript wallet generated the proofs outside the validator.
The Python driver exercised funding, two payments, wallet recovery, a
withdrawal and a repeated spend. After one validator missed four blocks
and rejoined, all five agreed on the 56 receipts and all 567 stored rows.
The repeated spend left the pool ledger unchanged. The height 84 archive
restored independently on Rust and Python, including retries after an
interrupted payment finalization and a lost commit acknowledgement.

Separate histories matched all 56 simulations in both encodings and
reproduced the 55 successes and one expected refusal at the quoted
budgets. The two payments and withdrawal each ran out of chi with one
less. This same-host exercise covers functional compatibility. The
[optional pool launch checks](MAINNET_LAUNCH_PLAN.md#optional-shielded-pool)
remain open.

### Local contention qualification on 20 December 2026

Four sequential five-validator runs used the same Rust builds as the
optional pool rehearsal. Standard and MatRiCT ran separately on one
arm64 Mac. Both used paid transfers. MatRiCT also changes account and
validator signatures, so the difference covers the whole profile.

With 24 senders waiting for admission, all transfers committed in five
paired trials at 72 transfers per second with and without 200 mixed
reads and simulations per second. At higher rates, a later nonce could
commit while an earlier admitted transfer was still pending. In six-second
trials at 288 and 480 transfers per second, standard missed 0 and 59
transfers and MatRiCT missed 30 and 92. All five stores confirmed the
higher nonces and exact recipient balances. A sender that needs every
payment to execute should wait for its successful receipt before sending
the next. Admission alone gives no inclusion guarantee.

Fresh networks then used 480 senders waiting for commitment and 240
mixed reads per second. All 10,560 transfers per profile committed.
The table includes the time to drain the last block in the achieved
rate. The last column also includes waiting to submit behind an earlier
payment. The two targets ran for 40 and 10 scheduled seconds respectively.

| Profile | Target transfers/s | Committed/s | Admission p95 (ms) | Broadcast to commit p95 (ms) | Scheduled to commit p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standard | 144 | 142.5 | 19 | 1,302 | 1,302 |
| MatRiCT | 144 | 141.8 | 53 | 1,392 | 1,392 |
| Standard | 480 | 427.8 | 76 | 1,198 | 1,662 |
| MatRiCT | 480 | 252.6 | 89 | 2,192 | 8,532 |

Neither profile sustained the peak target. Some scheduled reads went
unsent under load. A separate burst test directed 24 simulations at one
node ten times. The worker limit returned 204 busy replies on standard
and 209 on MatRiCT. Bound simulation concurrency and back off on busy
replies. All 40 private wallet simulations across five nodes succeeded
during the lower-rate MatRiCT run, including both payments and withdrawal.
While a validator was offline for four blocks and rejoining, confirmation
p95 reached about five seconds on both profiles. All five validators
agreed on blocks and receipts. Independent Rust and Python restores of
all four certified archives matched every row on the five stopped nodes.

Separate application tests repeated identical histories with quiet,
shared-client and separate-process readers. Four concurrent read and
simulation loops in another process reduced median paired throughput
by 13.8% on standard and 10.8% on MatRiCT. Admission accounted for
the largest increase in elapsed time. The 60 application runs preserved
the response bytes and state root within each matching input group.
Profile admission under load before changing worker counts.

### Admission and payment delivery on 20 December 2026

The native admission worker now checks a fresh view of committed state
while the owner can continue execution. A full check excludes publication
of a new parent. In 48 paired application sessions, fixed responses and
state roots agreed within each profile. Under continuous repeated checks,
the median longest check overlapping finalization fell from 55 to 0.9 ms
on standard and from 114 to 1.5 ms on MatRiCT. More checks ran during
each block. Median finalization time rose from 60 to 74 ms and from
120 to 133 ms respectively in that small three-block experiment.

On two instrumented five-validator networks, all validators admitted all
4,968 transfers per profile. Each of the 122 missing standard payments and
54 missing MatRiCT payments followed a higher nonce in the proposer's
candidate list. Replaying those lists with the new local payment ordering
included all 176 while preserving the original selections. A separate
relay fix lets a new connection retry an interrupted body request while
an earlier admission finishes.

With one outstanding transfer per sender, both profiles committed all
10,560 scheduled payments on fresh networks. Each also committed twelve
reversed pairs in nonce order and rejected a late lower nonce after a gap
committed. These tests used 480 senders and targeted 240 mixed reads/s.

| Profile | Target transfers/s | Committed/s | Admission p95 (ms) | Broadcast to commit p95 (ms) | Scheduled to commit p95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standard | 144 | 141.6 | 3 | 1,269 | 1,269 |
| MatRiCT | 144 | 141.7 | 7 | 1,631 | 1,631 |
| Standard | 480 | 434.6 | 50 | 1,218 | 1,672 |
| MatRiCT | 480 | 263.5 | 104 | 2,192 | 7,727 |

The same single-host and drain-time limits apply. A sender waiting only
for admission can still lose a payment. In two earlier six-second bursts
per profile targeting 480 transfers/s with 24 senders, seven of 5,760
MatRiCT payments were superseded. All standard payments committed.
These bursts preceded the last reconnect fix. In a separate short run on
the final build, all 4,968 standard payments and 4,967 MatRiCT payments
committed. The latter missed nonce 191 when 192 committed. A traced
repeat committed all 12,648 payments, so the exact candidate list for
the earlier miss remains unknown. Ordering applies within the proposer's
bounded list and never changes nonce validity. Wait for a successful
receipt before sending the next required payment.

### Python-free validator packaging on 20 December 2026

The [local image and rehearsal](https://github.com/xian-technology/xian-stack/blob/main/docs/VALIDATOR_IMAGE.md)
package Rust consensus and the application as separate processes. The
Linux ARM64 image ran as UID 10001 with a read-only root and one private
volume per validator. The host ran Python clients and wallet tools. The
containers had no Python interpreter, Python library or source mounts.

Both standard and MatRiCT passed two five-node rehearsals including paid
execution, simulation, voting and proposing on every validator, full restart
and catch-up after a forced stop. The private wallet also recovered, spent
and withdrew funds. A repeated spend was rejected after restart. Separate
mixed-load networks committed all 1,152 transfers per profile. Thirty
scheduled MatRiCT reads went unsent. These are functional checks on one
Docker host.

Four certified histories restored twice inside offline containers and
re-exported identically. Fresh Rust and Python restores of the two new
mixed-load archives matched all five stopped validators at each height.

### Native snapshot inspection and recovery

The unsigned validator image now uses Rust for full-store snapshot export,
inspection and recovery. The [operator guide](https://github.com/xian-technology/xian-stack/blob/main/docs/VALIDATOR_IMAGE.md)
describes the separate `init-snapshot` path. The standalone consensus CLI
retains its default inspector for existing installations. The container
selects `xian-replay` explicitly. The archive format, certificate verification,
trust inputs and consensus rules are unchanged.

Inspection checks the stored policy and committed marker and recomputes
the application root without writing to LMDB. It does not replace checking
the certified successor and trusted checkpoint. After preflight the installer
publishes the recovery proof and chain before making the application database
available. A retry will refuse a multiply linked database from a previous
installation. Use a fresh non-signing destination in that case.

Both profiles passed sequential five-validator rehearsals on Linux ARM64.
After stopping one validator the remaining four committed another payment.
A fresh replica with only the stopped peer's transport identity restored a
witnessed snapshot, caught up and agreed on receipts, balances and the
certified checkpoint. Four archives, including two earlier mixed-load
histories, re-exported byte for byte in isolated containers. These checks
cover single-host recovery. They do not qualify signer replacement or a
production deployment.

### Native operator integration and deployment qualification on 20 December 2026

The [CLI](https://github.com/xian-technology/xian-cli/tree/7f33ade)
prepares a fresh native home on request. The
[stack](https://github.com/xian-technology/xian-stack/tree/efc7c14)
records the selected sources, Cargo locks and pinned build inputs in a
separate manifest. The [deployment role](https://github.com/xian-technology/xian-deploy/tree/73d142b/roles/xian_malachite)
checks release approval and identity before initialization. Deployment
also checks the application genesis, replay seed, private store and runtime.
Keep the integrated default for existing homes. The two Rust executables
matched the previous snapshot rehearsal byte for byte.

On both profiles, `make validator-operator` checked fresh validator and
archive homes. Ansible-rendered Compose ran the image's configuration and
initialization commands. A local registry fixture exercised Cosign with a
test key. The release controller verified three of five test approvals for
the same image digest and recipe.

Five Linux ARM64 guests on one physical host ran the packaged executables
without Python. Each had a separate kernel, home disk and network interface.
The virtual switch added 10–22 ms per sender. All five voted, proposed
and agreed on finalized receipts and balances across reboots and a forced
outage. Each profile included 32 ordinary transfers, four while a guest
was offline. MatRiCT also exercised wallet recovery, withdrawal and spent
note rejection. These were functional trials with sequential payments.

In separate five-validator container drills a fresh replica restored a
certified snapshot and rejoined with the original external signing authority.
Both profiles resumed proposing after restarting that authority. Stale
consensus state was rejected. The launcher now gives consensus time to
print the reason if the application disconnects first.

### Remaining acceptance checks

Keep the signed deployment unchanged until the native release has passed
the production registry, workflow identity and independent approval process.
Rehearse the full playbooks on separate physical hosts, including clock
synchronization, persistent signing authority, rolling restart, failure
recovery and sustained load over real network links. The current Ansible
path uses Python on the controller and managed hosts. Keep indexing,
dashboards and wallet proofs external.
