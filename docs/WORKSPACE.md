# Xian Workspace

This is the durable front door for the sibling-repo Xian workspace.

The workspace model is intentionally a set of independent Git repositories in
one parent directory, not a monorepo. Keep the directory names stable because
local file dependencies, CI jobs, documentation links, and cross-repo validation
all assume the sibling layout.

## Expected Layout

```text
.../xian/
  xian-meta/
  xian-abci/
  xian-contracting/
  xian-py/
  xian-js/
  xian-stack/
  ...
```

`workspace-repos.json` is the source of truth for the current repo list,
convention tier, default clone policy, and explicit exemptions.

Use Python 3.14 for development, automation and release jobs. Check
`python3 --version` in the workspace before running helpers. With pyenv
and a 3.14 interpreter installed, run `pyenv local 3.14` in the parent
directory that holds the checkouts. In CI, select 3.14 before running
Python helpers, including the sibling SHA report.

To inspect or recreate the layout:

```bash
cd xian-meta
python3 ./scripts/bootstrap_workspace.py --workspace-root .. --dry-run
python3 ./scripts/check_repo_conventions.py --workspace-root ..
python3 ./scripts/report_workspace_shas.py --workspace-root ..
```

The bootstrap script only clones missing repos. It does not pull, reset, or
rewrite existing checkouts.

## Optional Repositories

`xian-wallet-cli` owns the terminal wallet and signing workflows. Install it as
described in its README or clone it explicitly for development:

```bash
git clone https://github.com/xian-technology/xian-wallet-cli.git ../xian-wallet-cli
python3 ./scripts/check_repo_conventions.py --workspace-root .. --repo xian-wallet-cli
```

Default convention checks allow the optional wallet checkout to be absent and
validate it when present. Selecting it with `--repo` requires its checkout
unless explicitly allowed through `--allow-missing`.

## Progressive Disclosure

Start with the narrowest page that matches the question, then follow links only
when the task needs more depth.

| Question | Start Here |
| --- | --- |
| What repos exist and how do I clone them? | `workspace-repos.json`, then this page |
| What must each repo expose at the root? | `docs/REPO_CONVENTIONS.md` |
| What should an agent read before editing a repo? | that repo's `AGENTS.md`, then the relevant README |
| What is the change discipline before push? | `docs/CHANGE_WORKFLOW.md` |
| How do I check graph freshness and find affected code? | `docs/CODE_GRAPH_WORKFLOW.md` |
| What should operational logs contain and retain? | `docs/OPERATIONAL_LOGGING.md` |
| What is ready for a future public network launch? | `docs/MAINNET_LAUNCH_PLAN.md` |
| What is the compiler/runtime launch status? | `docs/COMPILER_RUNTIME_LAUNCH_STATUS.md` |
| What is the overall product direction? | `docs/XIAN_MISSION_AND_PRODUCT_STRATEGY.md` |
| What VM design documents exist? | `docs/XIAN_VM_EXECUTION_MODEL.md` and linked VM docs |
| How could new chains choose a different language, cost policy or VM? | `docs/CHAIN_EXECUTION_PROFILES_PLAN.md` (proposed; fresh chains only) |

Repo-local files remain authoritative for repo-local behavior. Use
`xian-meta` for shared contracts and cross-repo orientation, then dive into the
owning repo for implementation details.

## Network Scope

The current codebase runs fresh chains on Malachite. Use a local node, the
five-validator localnet, or the explicit draft mainnet launch manifest. There
is currently no active public testnet or public mainnet.

Do not add public chain IDs or public RPC endpoints to repo defaults until a
new launch manifest is final, rehearsed, and linked from
`docs/MAINNET_LAUNCH_PLAN.md`. The draft chain ID reserved for the new
current-codebase mainnet is `xian-mainnet-1`.

## Exemptions

The workspace manifest exempts forks, upstream-shaped repos, and historical
references from shared Xian repo conventions.

`xian-migration` is an optional, maintained offline tool for rehearsing legacy
exports against a pinned V2 compiler and node. Clone it separately for migration
work and validate its pins with its own tests. The fresh V2 launch uses the
balance-only workflow in `xian-configs` independently of this tool.

## CI Reproducibility

Cross-repo CI may still check out sibling `main` branches for fresh integration
coverage during pull requests. Scheduled or manually dispatched cross-repo
smoke jobs should use pinned sibling SHAs unless an accepted launch manifest
defines a different set. Any workflow that checks out sibling repos should
report the resolved sibling SHAs using:

```bash
python3 ./scripts/report_workspace_shas.py --workspace-root ..
```

Those SHAs make failures bisectable without replacing the release path's pinned
manifests.

The nightly `cross-repo-smoke.yml` pins `xian-js` and the two wallets. Move the
three commits after each of their releases. The run fails while one of them is
older than the last release.
