# xian-meta

[![CI](https://github.com/xian-technology/xian-meta/actions/workflows/validate.yml/badge.svg)](https://github.com/xian-technology/xian-meta/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

`xian-meta` holds what the Xian repos share: the list of repos, the rules they follow, and
the designs that span more than one of them. Start here if you are new to the workspace or
work across several repos.

It contains no runtime code. Implementation details and backlogs of a single repo stay in
that repo.

## Overview

```mermaid
flowchart LR
  CrossRepoNeed["Cross-repo design need"] --> MetaDocs["Design contract in xian-meta"]
  MetaDocs --> OwningRepos["Owning implementation repos"]
  OwningRepos --> RepoDocs["Repo docs and READMEs"]
  RepoDocs --> Validation["Validation gates"]
  MetaDocs --> Conventions["Conventions and templates"]
  Conventions --> WorkspaceCheck["check_repo_conventions.py"]
```

| Question | Read |
| --- | --- |
| How is the workspace laid out, and which repo owns what? | [docs/WORKSPACE.md](docs/WORKSPACE.md) |
| What does a repo look like, and its README and `AGENTS.md`? | [docs/REPO_CONVENTIONS.md](docs/REPO_CONVENTIONS.md) |
| What do I copy to start a README? | [root template](docs/README_TEMPLATE.md), [folder template](docs/FOLDER_README_TEMPLATE.md) |
| What has to run before a push? | [docs/CHANGE_WORKFLOW.md](docs/CHANGE_WORKFLOW.md) |
| Where does a design for several repos go? | here first, then into the owning repo |
| What is ready for a public launch? | [docs/MAINNET_LAUNCH_PLAN.md](docs/MAINNET_LAUNCH_PLAN.md), [docs/COMPILER_RUNTIME_LAUNCH_STATUS.md](docs/COMPILER_RUNTIME_LAUNCH_STATUS.md) |
| Could a new chain choose its own language, costs or VM? | [docs/CHAIN_EXECUTION_PROFILES_PLAN.md](docs/CHAIN_EXECUTION_PROFILES_PLAN.md) (proposed) |
| What is Xian for? | [docs/XIAN_MISSION_AND_PRODUCT_STRATEGY.md](docs/XIAN_MISSION_AND_PRODUCT_STRATEGY.md) |

## Quick Start

You need Python 3.14 and git. Clone this repo into an empty folder, then let it clone the
others beside it:

```bash
mkdir xian && cd xian
git clone https://github.com/xian-technology/xian-meta.git
cd xian-meta
python3 ./scripts/bootstrap_workspace.py --workspace-root .. --dry-run   # show the commands
python3 ./scripts/bootstrap_workspace.py --workspace-root ..             # clone what is missing
```

`workspace-repos.json` decides which repos are cloned. Existing checkouts are left alone.
`xian-bridge` is private. Without access the script names it at the end, after it has cloned
the others.

## Principles

- **Standards, not implementations.** How repos are structured, checked and coordinated
  belongs here. Behavior belongs in the owning repo.
- **Shared contracts first.** A design that spans several repos is written here before
  anyone implements it.
- **Local notes stay local.** Plans and follow-ups of one repo go into its
  `docs/BACKLOG.md`.
- **One pattern everywhere.** A new documentation pattern starts here, then spreads.
- **Written for people.** READMEs serve an engineer who evaluates or uses a repo.

## Key Directories

- `docs/` — conventions, workflows and cross-repo designs, indexed in
  [docs/README.md](docs/README.md)
- `scripts/` — workspace checks and helpers, described in
  [scripts/README.md](scripts/README.md)
- `tests/` — tests of the scripts
- `workspace-repos.json` — all sibling repos with tier, category, clone policy and
  exemptions
- `release-units.json` — published packages and images, and what they depend on

## Validation

```bash
python3 ./scripts/bootstrap_workspace.py --workspace-root .. --dry-run
python3 ./scripts/check_repo_conventions.py --workspace-root ..
python3 ./scripts/report_workspace_shas.py --workspace-root ..
python3 -m unittest discover -s tests
```

`check_repo_conventions.py` checks the root files, license and documentation of every repo
in `workspace-repos.json`. `report_workspace_shas.py` prints the commit of each checkout.

## Related Docs

- [AGENTS.md](AGENTS.md) — guidance for AI agents and contributors
- [docs/README.md](docs/README.md) — index of all shared docs and designs
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — what this repo owns and what it leaves out
- [docs/BACKLOG.md](docs/BACKLOG.md) — open work and follow-ups
- [docs/VALIDATOR_OPERATIONS_RUNBOOK.md](docs/VALIDATOR_OPERATIONS_RUNBOOK.md) — validator and governance rehearsals
- [docs/CODE_GRAPH_WORKFLOW.md](docs/CODE_GRAPH_WORKFLOW.md) — code graphs and dependency queries
- [docs/CODE_GRAPH_COMPARISON.md](docs/CODE_GRAPH_COMPARISON.md) — Graphify and GitNexus compared on Xian code
- [`xian-map`](https://github.com/xian-technology/xian-map) — interactive map of all repos

## License

MIT, see [LICENSE](LICENSE).
