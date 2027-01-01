# Compiler Runtime Launch Status

This page reconciles the compiler and VM launch status across the workspace.
Repo-local architecture docs remain useful, but this page is the current
cross-repo status reference before a public launch.

## Version State

Resolve component versions from the selected stack release's
[`release-manifest.json`](https://github.com/xian-technology/xian-stack/blob/main/release-manifest.json)
and its release assets. The manifest pins component commits; each pinned
component's package metadata gives its version. Use the manifest from the
release tag being deployed, rather than assuming the current branch represents
the installed release. PyPI release histories for
[xian-tech-contracting](https://pypi.org/project/xian-tech-contracting/#history),
[xian-tech-vm-core](https://pypi.org/project/xian-tech-vm-core/#history), and
[xian-tech-py](https://pypi.org/project/xian-tech-py/#history) record published
package versions. This readiness page deliberately does not duplicate those
version numbers or image-publication claims.

Stable component releases are not a public-network launch by themselves.
Current-code defaults remain local until an explicit public launch manifest is
accepted and the launch gates below are closed.

## Current Implementation State

- The current source tree targets fresh `xian_vm_v2` genesis using the
  [V2 numeric specification](NUMERIC_PROFILE_V2.md). Standalone compilation
  defaults to that profile. Public `ContractingClient` execution is V2-only;
  explicit V1 profiles and V1 drivers are rejected. Every transaction, simulation,
  contract view, genesis deploy and local client call runs in Rust (vm-core
  `BlockExecutor` / `execute_tx`); there is no Python execution path. Current
  code does not execute V1: V1 compilation, IR validation and stored-value
  encoding remain for migration and archival tooling, and V1 execution or
  historical replay uses the pinned older release. The optional
  `xian-migration` tool targets V2 when recompiling legacy contract source.
- The current V2 execution revision is `xvm-execution-23` with gas schedule
  `xvm-gas-8`. Use `runtime_info("xian_vm_v2")` from the selected build to
  confirm the revisions for a release. Revision 11
  priced size-dependent work (text scans, comparisons, boundary values, hash
  scans) by size and capped one V2 transaction at 1,000,000 chi; revision 12
  gave V2 dictionaries a hash index with in-place mutation; revision 13
  bounded storage keys at LMDB's 511 bytes; revision 14 reads a `__delta__`
  wire value only as `[days, seconds]`, two integers, stores timedeltas and
  bytearrays, and moves the app hash to `xian-state-root-v3`, whose leaves
  hash each value's stored bytes rather than its receipt JSON. Revision 14
  also pays a failed paid transaction's charged fee out through the governed
  reward split (the developer share goes to the validators) instead of
  debiting it without a recipient. Every chain fee
  mode carries hard caps in `__fee_policy` (`max_tx_chi` 200,000 and
  `max_block_chi` 3,000,000 by default). V2 failure messages preserve the outer recognized
  exception type, so message text cannot change the reported error category.
  Revision 15 charges canonical IR reads before module preparation with the
  transaction's shared budget, including dynamic loads. Cache warmth does not
  change charges. A transaction prepares at most 512 modules and 16 MiB of IR,
  even with metering disabled; block-local module caches have the same bounds.
  Revision 16 adds native account transitions, fail-closed legacy signature
  checks and a metered ML-DSA-65 host call. Revision 17 meters native
  MatRiCT+ payment verification and retires the legacy proof host. Revision 18
  counts each nested call’s cost once when splitting developer rewards.
  A contract factory and the constructors it invokes share a transaction’s
  pending writes in call order. Revision 19 enforces one metered write
  budget across the entire transaction, including constructors. Storage
  encoders check the expanded representation against decoder limits.
  Integer-to-decimal promotion restores canonical order for sets and frozen sets.
  Revision 20 rejects hash keys and prefixes that fail to render. Clearing a
  variable restores its local default immediately. Per-contract reward records
  carry fractional remainders so their sum matches each developer's credit.
  Revision 21 applies the governed `__chi_minimums` record to metered
  transactions before the unused-budget charge. Fresh genesis requires
  at least 250 chi and one chi per started 16 signed wire bytes.
  Revision 22 verifies registered account proofs (`crypto.verify_account`).
  The app hash is now `xian-state-root-v4`: a binary trie over SHA-256 key
  paths whose depth stays near log2(keys); the v3 treap's depth could be
  ground by an attacker. The state-root format is a component of protocol 1.
  Exported `*args: T` / `**kwargs: T` check and promote each extra argument
  as `T`. Contract proofs sign with the dedicated `contract_proof` role and
  bind the verifying contract (`ctx.this`).
  The VM reports one exact host API revision (`xvm-host-api-3`); the node
  refuses to start on any other.
  The transaction admission revision is `xian-fastpath-admission-8`.
  Strict native pool calls carry one operation-specific binary record.
  Use matching wallets, VM, node and genesis on fresh experimental networks.
- Genesis writes an execution schedule to `__execution_policy`. The schedule
  names the protocol that runs from each height. Protocol 1 bundles the
  revisions above with execution rules. A release implements a range of
  protocols and replays every height from its replay floor. A later protocol
  ships in a release and activates at a governed height
  (`propose_protocol_upgrade`). It needs at least `min_lead_blocks` between
  approval and activation, and a cancellation must land by
  `cancel_cutoff_blocks` before activation. Public networks use 10,000 and
  1,000 blocks; local networks use 20 and 5. A node whose release lacks the
  next height's protocol stops after the height before it with exit code 86
  and refuses to restart until the operator installs a supporting release.
  It never runs a block under other rules. Release images contain no test
  protocols. The localnet `full` suite crosses a test-only protocol 2
  that charges one more base chi.
  State committed before the schedule existed has no protocol entry. That
  includes earlier V2 revisions and `xian-state-root-v3`. Such state requires
  its matching pinned runtime or a fresh genesis.
- Deployment is source-backed: clients submit cleartext source, and validators
  compile and persist canonical IR on admission. Fresh V2 genesis commits
  compiler admission revision `xian-admission-11`, which refuses imports of
  invalid contract names (E026) and of the contract itself (E027), statements whose
  indentation is not what the source shows (E028) or that Python cannot compile (E029),
  annotations the VM cannot enforce, and misplaced or misspelled storage declarations.
  Public export names and
  named parameters must be callable through transaction admission. Failed
  deployments report diagnostic ranges against the submitted source in receipts.
  An unexpected end of input marks a point at the end of the source.
  Successful deployments persist normalized source and canonical IR.
  The compiler rejects the retired proof module, lowers ML-DSA-65 verification
  to its metered host call, and retains character columns for f-string spans.
- The Rust compiler core builds and validates `xian_contract_artifact_v1`
  artifacts and the deploy pair (normalized source plus canonical IR) in one
  implementation. The standalone linter links the Rust compiler and VM crates
  directly. `xian contract build-artifacts` calls the Python binding
  (`xian_compiler_core`), `contracting.artifacts` delegates to that binding,
  and the browser tools use the WASM build. Python and WASM artifacts are
  byte-identical.
- Browser/Node and CLI consumers have native compiler integration paths.
- The VM baseline has moved past pure validation: native execution covers a
  bounded but real `xian_ir_v1` subset, source-backed native deployment,
  deployment staging, runtime metrics, and localnet E2E coverage.
- Canonical source-to-runtime compilation is the deployment admission boundary;
  offline artifact builders remain for diagnostics and CI.
- The Rust compiler core is authoritative for source-to-IR output and
  diagnostics across Python bindings, WASM/JavaScript, the standalone linter,
  and native node deployment admission. Current contract execution uses the
  native VM without a CPython executor, bytecode transformer or line tracer,
  and without a Python execution host.
- Compiler admission enforces identical deterministic bounds across those
  surfaces: 128 KiB source, 50,000 syntax nodes, depth 64, 100,000 tokens,
  4,096 tokens per logical line, 1 MiB canonical IR JSON, and 512
  contract-handle inference passes.
- Accepted and rejected shared fixtures exercise byte-identical artifacts and
  stable diagnostics across Rust, Python, WASM/JavaScript, linter, and node
  admission.

## Closed Compiler Gates

- compiler authority is the Rust `xian-compiler-core`
- public bindings and node admission share canonical source/IR behavior
- rejected fixtures and compile-limit diagnostics are stable across the locally
  available public surfaces
- node-side deployment derives IR from source and rejects client-supplied IR
  artifacts

## Supported Platforms and Compatibility Evidence

Linux x86-64 and ARM64 are the server validation targets. Apple Silicon macOS
is supported through the ARM64 Docker runtime, with native macOS compiler and
contract-runtime tests providing additional evidence. Windows node operation
is unsupported and is not a launch gate. Package build availability does not
expand the supported node platforms.

The Localnet Safety workflow replays the same source-network corpus on native
Linux x86-64 and ARM64 runners. Each replay builds from the corpus's recorded
repository commits and compares every block's application hash and transaction
results. Require successful artifacts for the selected revisions; a workflow
definition or an emulated run alone is not native cross-platform evidence.

The native Contract Determinism campaign complements block replay with exact
compiler/runtime observations across Linux x86-64, Linux ARM64 and Apple Silicon
macOS. Release evidence must include successful campaigns on all three actual
platforms and an exact comparison of their observations for the same pinned
source and corpus digest. Require canonical Rust compilation of authored source;
a Python-harness deployment path is not equivalent admission evidence. Missing
platforms, partial runs or a workflow definition alone do not satisfy this gate.
See `../xian-contracting/tests/determinism/README.md` and its linked workflow for
the campaign and artifact contract. These finite checks do not prove determinism
for every possible contract or replace semantic correctness tests.

The compatibility corpus compares the current VM with pinned historical
results for the contract sources and call sequences committed in the workspace.
The launch starts from the approved V2 genesis and its committed contract
sources and allocations.

The versioned application corpus is documented in
`../xian-contracting/tests/compatibility/applications/README.md`. It preserves
exact historical inputs and documents constructor-context and fixed-decimal
square-root differences explicitly. Source admission and behavioral execution
are separate evidence: indexed display code can be lossy, and untyped BDS state
is not a substitute for an authenticated typed checkpoint.

The compiler rejects ambiguous literal text in f-string format specifications
during source admission. The native VM bounds aggregate f-string output to
128 KiB. Review remaining source-admission decisions against the proposed
contract corpus before launch.

## Launch Gates

The compiler gates above do not make the runtime launch-ready by themselves.
The remaining launch gates are:

- five-node E2E, localnet release checks, and VM runtime metrics pass from the
  pinned release manifest
- native Contract Determinism evidence passes the same-corpus, exact-observation
  comparison across all three required platforms for the pinned release
- the consensus/bootstrap gate in
  [Mainnet Launch Plan](MAINNET_LAUNCH_PLAN.md#fresh-malachite-release-gate)
  passes from the pinned Malachite node and matching application, including
  certified snapshot restore, pre-checkpoint evidence, pruning, restart and replay
- docs, SDK examples, and product defaults all describe source-backed
  deployment consistently
- an explicit public-network launch manifest pins the accepted stable
  component train, network identifiers, and public endpoints

## Related Source Docs

- `../xian-contracting/docs/RUST_COMPILER_CORE.md` describes the compiler
  architecture and original authority gates.
- `XIAN_VM_FOUNDATION_BASELINE.md` records the first V1 implementation slice.
- `LOCALNET_E2E_RUNBOOK.md` links the current five-validator localnet and
  release-safety validation flows.
