# Validator runtime and Python developer experience

Keep Python a first-class language for writing contracts, testing, simulation,
deployment, the SDK and operator tools. Move responsibility for deciding and
persisting a block into Rust in independently verifiable steps. The long-term
goal is a validator that can follow the chain, propose, execute, commit and
recover without a Python interpreter. Today the Python application is required.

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

## Phase 3 — Optional Python on validators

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
