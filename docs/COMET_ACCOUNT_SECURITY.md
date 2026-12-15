# Account and validator security on CometBFT

This document covers the archived CometBFT rehearsal. For a fresh Malachite
chain, use the [launch plan](MAINNET_LAUNCH_PLAN.md) and
[current runtime policy](COMPILER_RUNTIME_LAUNCH_STATUS.md).

The rehearsal used the CometBFT v0.40.0 consensus engine at source commit
`0880b4d378f347ab16e54ec677ff50d803f37d62`. The candidate stack adds a 2 ms
ABCI socket flush patch with SHA-256
`cd1b4d4fc38d108ad57e557cb9d15a0cdce044c2c2c21324166dee39e2cc8d00`. It batches messages
on the local application connection. Account and validator authorization,
block validation and Comet peer cryptography follow the rules below. A
public release, chain identity, funded allocations, validator keys and
network upgrade each require explicit operator acceptance. [Patched candidate recipe](https://github.com/xian-technology/xian-stack/blob/adffa98947ff6c3d21a741e21994c70598b0ce48/release-manifest.json) · [Socket timer patch](https://github.com/xian-technology/xian-stack/blob/adffa98947ff6c3d21a741e21994c70598b0ce48/docker/cometbft-abci-flush-2ms.patch)

The original security rehearsal used the stock binary. [Stock control recipe](https://github.com/xian-technology/xian-stack/blob/44e329927fb8f96d85b225f99d349cc76e82aba2/release-manifest.json)

## Who can sign

| Chain or account state | Authority |
| --- | --- |
| Historical chain without a registry policy | Existing Ed25519 transaction rules. Operators must run the execution revision committed by the network. |
| Migration policy v1, unenrolled address | Legacy Ed25519. Enrollment needs the existing key and proofs from both incoming roles while enrollment is open. Closing enrollment alone leaves unenrolled funds under classical authority. |
| Enrolled account | Both Ed25519 and ML-DSA-65 for the same role, epoch and transaction. No alternate legacy envelope. |
| Fresh strict policy v2 | Full account records at genesis for funded addresses and authorities. A new self-certifying address can be funded before the holder registers it. Legacy enrollment and classical sends are invalid. |
| Validator on the strict chain | A dedicated ML-DSA-65 consensus key signs Comet proposals and votes. The 64-hex staking account, Comet peer ID and voting key have independent roles. |

Client-visible sender strings remain 64 lowercase hex characters. Migration
preserves an enrolled sender's exact ID, balances, allowances and contract
identity. A fresh v2 master derives an ID from an initial public descriptor
that commits to active and recovery keys. Rotation and recovery increment the
epoch without changing this ID. The current recovery pair approves either
replacement and each incoming role proves possession. Keep
the recovery backup physically separate from routine signing material.

The candidate requires execution revision `xvm-execution-17`, compiler
admission `xian-admission-6`, transaction admission `xian-fastpath-admission-4`
and account authorization `xian-account-authorization-2`. Genesis, persisted
state and snapshots must match the node's execution policy.
The stricter suite is a coordinated consensus change. An Ed25519 signature
obtained after Ed25519 breaks cannot establish prior ownership of an
unenrolled historical address. Freeze such claims at the agreed cutover or
settle them through an independently authenticated process. A historical
snapshot or account balance proves the amount at an address, not who holds it.

Changing a signature algorithm requires a new execution and admission
revision, a versioned signing transcript, independent sign/verify vectors
and a coordinated activation height or new genesis. During migration, bind
replacement keys to the same account using the still-trusted current
authority and proof of possession of every new role. Commit the replacement
and increment the epoch before authorizing ordinary sends with the new
suite. Validators select one required suite for each height. Reject unknown
suites, stale epochs and retired keys. If every component of an active
authority is compromised, ownership needs an independently trusted recovery
record or checkpoint. Choosing another algorithm in a wallet cannot repair
that loss.

## Trust boundaries

| Failure | Consequence |
| --- | --- |
| Integer factoring becomes practical | SHA-256 content pins, ML-DSA votes and hybrid spends do not use RSA. RSA-based package distribution, TLS or host administration remain risks wherever those credentials can replace a trusted binary or a pin. |
| secp256k1 breaks | No native spend or vote on the strict profile requires secp256k1. Ethereum addresses, externally controlled assets and external sign-in credentials inherit the security of their own systems. |
| Ed25519 breaks | The other required account signature and the ML-DSA-only validator allowlist still bind transfers and consensus. Unenrolled v1 funds and Ed25519-only validators lack that protection. |
| BN254 breaks | The native pool uses MatRiCT+ and the current runtime has retired the Groth16/BN254 verifier. Existing shielded pools require separate backing and redemption decisions before cutover. Public transfers on a fresh strict chain do not depend on a BN254 proof. |
| All elliptic curves break | The preceding strict account and validator rules still apply assuming ML-DSA, hashing and independent key custody hold. Comet peer identification and SecretConnection use Ed25519 and X25519. Peer impersonation, partition, stale RPC responses and eclipse remain possible. Consensus signatures cannot guarantee availability. |
| ML-DSA-65 breaks | Hybrid spending still requires Ed25519 while it remains sound. ML-DSA-only finality and single-suite signed snapshots lose authenticity. Coordinate an upgrade from an independently accepted checkpoint before trusting new finality. |

For validator finality, assume strictly less than one third of voting power is
Byzantine, honest validators enforce the same execution rules and signing
state survives restarts. Progress requires timely communication among more
than two thirds. Treat the peer handshake, RPC provider, snapshot signer,
release distribution and SSH/admin credentials as separate authorities. A
full-store snapshot trusts its publisher for the checkpoint's contents and
freshness. A client seeking independent finality verifies the commit from its
trusted chain anchor and checks the application commitment at the correct
height.

The optional private-validator deployment confines a node to loopback and
an operator-provisioned WireGuard interface. Each enrolled peer pair must
have a distinct random 256-bit preshared secret and a pinned mapping between
overlay IP, WireGuard key and Comet peer ID. Secret distribution, host
administration and the namespace anchor are trusted. This closes the direct
public peer route for those validators. The public peer protocol, RPC
clients and other infrastructure have their own trust assumptions.
The mesh requires one secret per peer pair. [WireGuard protocol](https://www.wireguard.com/protocol/)

## Release and measurement

Keep the image digest and the exact network manifest digest under independent
operator control. Anchor genesis, snapshot keys, the validator set and the
accepted execution revision. Include ordinary spends and validator churn in
replay. Rehearse loss of the active device, recovery, stale signatures after a
rotation, restart between application commit and consensus acknowledgement,
and joining a new node from an authenticated checkpoint.

The raw ML-DSA-65 public key is 1,952 bytes and the signature is 3,309 bytes.
The strict ordinary-spend wire prefix is hex `58 49 41 4e 01`, followed by
the fixed-size binary authorization frame and canonical UTF-8 payload. The
migration envelope and infrequent key transitions use the established JSON
transport. A strict network accepts exactly one wire form for an ordinary
spend. The transaction ID hashes the bytes passed to CometBFT.

Compare identically funded, paid transfers on matched validator sets,
network topology, block byte/gas limits and storage. Report offered, accepted
and finalized rates separately, latency percentiles, backlog/drain time,
envelope and commit bytes, and CPU per final transfer. Include cold
verification and warm-cache admission. A single-host run gives a local
envelope; check constrained uplinks and target validator hardware before
setting a public throughput target.

### ABCI timer measurements

Four validators on one 8-core Apple M1 with 16 GiB used loopback links and the
same strict signed corpus. Each arm offered 400 transfers per second, capped
outstanding submissions at 500 and drained 9,600 successful transactions.
Goodput includes the wait for capacity and the final drain. The idle admission
probe submitted twelve separate transfers at one per second. [Benchmark methodology](https://github.com/xian-technology/xian-stack/blob/adffa98947ff6c3d21a741e21994c70598b0ce48/docs/ACCOUNT_BENCHMARK.md)

| Local ABCI socket timer | Confirmed transfers/s | Submission to successful receipt p95 | Idle CheckTx median |
| --- | ---: | ---: | ---: |
| Upstream 20 ns | 168.20 | 3.41 s | 2.54 ms |
| Selected 2 ms patch | 230.49 | 2.61 s | 4.54 ms |
| Experimental 20 ms patch | 240.58 | 2.46 s | 24.80 ms |

The 2 ms setting gained 37% in confirmed throughput over the strict upstream
control and added 2 ms to median idle admission. The 20 ms arm gained a
further 4% in throughput at the cost of roughly 20 ms more idle admission
latency. The P2P flush interval was 100 ms in all arms. The harness checked
receipts, recipient balances, block and app hashes, and quorum signature sizes
on all four validators.

Two separate four-validator Linux rehearsals checked interoperability. One
used four patched binaries. The other used two stock and two patched
binaries. Each network finalized eight paid, hybrid-authorized transfers.
All four validators in each network agreed on the commit block, subsequent
application hash and recipient balance. The decision carried a quorum of
3,309-byte ML-DSA-65 votes. Independent validator hosts, WAN conditions
and a sustained production workload still require qualification.
