# Repository Conventions

## Goal

The main `xian-technology` repos should be easy to traverse quickly for both
humans and AI agents.

The convention is designed around:

- predictable root files
- a stable place for future work and architecture notes
- short folder-level entrypoints at architectural boundaries
- human-first root READMEs that describe current usage clearly

## `xian-meta` Scope

`xian-meta` is the shared standards repo for the Xian workspace.

It should contain only:

- shared repo conventions
- shared change-workflow rules
- cross-repo architectural or protocol designs
- stack-wide standards that define a common contract before implementation

It should not become:

- a global backlog for all future work
- a duplicate of implementation-repo architecture docs
- a storage place for repo-local redesign notes
- a replacement for `docs/BACKLOG.md` in the owning repos

Rule of thumb:

- if a note mainly affects one repo's internals, keep it in that repo
- if a note defines a shared contract across multiple main repos, `xian-meta` is the right home

## Required Root Files

`workspace-repos.json` declares each repo's convention tier.

Full-tier repos should have:

- `README.md`
- `AGENTS.md`
- `LICENSE`

Full-tier repos should also expose two stable internal note entrypoints:

- `docs/ARCHITECTURE.md`
- `docs/BACKLOG.md`

Exception:

- the public docs site repo may keep these internal notes under a hidden `.meta/` directory so they do not become part of the published site.

Light-tier repos should have:

- `README.md`
- `AGENTS.md`
- `LICENSE`

Repos with releases also keep a [changelog](#changelog) for each package.

Light-tier repos may add `docs/ARCHITECTURE.md` and `docs/BACKLOG.md` when
their operational or security surface grows. Promote them to the full tier once
those files become required for safe orientation.

Exempt repos are intentionally outside the shared checker. Forked upstream
repos should be marked exempt instead of silently failing to match local
conventions.

## License

Every non-exempt repo is MIT-licensed unless `workspace-repos.json` records a
license exception for it. The root `LICENSE` file carries the standard SPDX MIT
text with the holder line
`Copyright (c) <first-year>-<current-year> Xian Technology`, where the first
year is the year of the repo's first commit (a single year when both match).
The checker requires the file and the title of the repo's license.

A license exception is two manifest fields on the repo entry: `license`, an
SPDX id the checker knows (`GPL-3.0-only`), and `license_reason`, why the repo
cannot be MIT. The checker then requires that license's text in `LICENSE`
instead of MIT. There is one exception:

- `xian-contracting` is `GPL-3.0-only`. `src/contracting`
  (`xian-tech-contracting`) derives from Lamden's contracting, which its author
  last licensed under GPL-3.0, so the package and the repo root stay
  GPL-3.0-only. The packages under its `packages/` are Xian's own work and MIT,
  each with its own `LICENSE`; none of them may depend on or import
  `contracting` at runtime (xian-contracting tests this), so the SDKs built on
  them stay MIT.

- Package metadata names the package's license, normally `MIT`: `license = "MIT"` with
  `license-files = ["LICENSE"]` in `pyproject.toml`, `"license": "MIT"` in
  `package.json`, `license = "MIT"` in `Cargo.toml`.
- A package built from a sub-directory carries its own copy of the root
  `LICENSE`, because its sdist, wheel, crate or npm package cannot reach the
  repo root. A `package.json` that restricts `files` lists `LICENSE`.
- Vendored third-party code keeps its own license and notices next to the
  code, and the owning package's license expression names it, for example
  `MIT AND OLDAP-2.8` for the LMDB sources in `xian-vm-core`.
- Exempt forks keep their upstream license.

## Meaning Of The Standard Files

- `README.md`: public repo entrypoint
- `LICENSE`: the repo's license (MIT unless the manifest records an exception)
- `AGENTS.md`: fast AI/operator orientation for the repo
- `CHANGELOG.md`: what changed for users in each release, and the next version
- `docs/ARCHITECTURE.md`: major components, ownership, dependency direction
- `docs/BACKLOG.md`: future work, open problems, follow-up items, and links to deeper notes

## Changelog

Every package and app in `release-units.json` has a `CHANGELOG.md`, at the repo
root or in the first of its `paths`. It sets the next version, and its text
becomes the GitHub release notes. Write the entry in the same commit as the
change:

```markdown
# Changelog

## Unreleased

### Added

- Names can be renewed from the wallet.

### Fixed

- A swap no longer runs out of chi when the pool is new.

## 0.6.2 - 2026-12-24
```

The largest heading under `Unreleased` decides the version:

| Heading | Use it for | Next version |
| --- | --- | --- |
| `Fixed` | a corrected fault, also in performance or security | patch |
| `Changed` | other behavior, including anything all nodes must adopt together | minor |
| `Added` | something new | minor |
| `Breaking` | users have to change their code, data or setup | major, or minor before 1.0 |

- Write for the people who use the package. Say what is different for them and
  what they have to do, not which functions changed.
- Leave out changes nobody outside the repo can notice, such as tests, CI,
  READMEs and refactoring.
- A release that only moves to newer Xian packages also needs an entry.
- Releasing moves the entries below a heading with the version and the date.
  `xian-stack` does that for the core packages. For an app, run
  `python3 ../xian-meta/scripts/changelog.py release X.Y.Z` in its repo.
- Never edit the section of a published version.
- Once a version is prepared but not released yet, put new entries into its
  section. Nothing may stand above it until its tag exists.

`check_release_catalog.py` checks the format and the last rule. Every repo with
releases runs it in `.github/workflows/changelog.yml` when a changelog changes;
copy that file from `xian-cli` for a new one.

## Workflows

Every GitHub action is pinned to a full commit, because a tag such as `v7` can be
moved to other code. `xian-meta/action-pins.json` holds the one commit that all
repos use:

```yaml
uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7
```

- In a new workflow, write the action without a commit and run
  `python3 ../xian-meta/scripts/action_pins.py sync`. An action that is not
  listed yet needs an entry first.
- Nothing updates the commits by itself. Before a release train, run
  `action_pins.py update` and then `sync`, and let CI pass in every repo.

Every release workflow uses the same steps from `xian-meta/.github/actions`:

| Action | What it does |
| --- | --- |
| `check-release` | requires a commit on `main`, matching versions and a changelog section, and returns the notes |
| `check-dist` | accepts one source archive and the wheels of a Python package |
| `publish-npm` | publishes a fixed set of npm packages and keeps one that is live already |
| `github-release` | creates the GitHub release, or adds the files a broken run left out |

Give each GitHub asset a unique filename, even across directories. Include
one tarball per npm package and list each package once. The npm step checks
the whole batch for conflicts with existing packages before it starts
publishing. If a later upload fails, retry with the same files.

Run `check-release` before anything is published. Building and testing stay in
each repo. After a change to these actions, push `xian-meta`, run
`action_pins.py update xian-technology/xian-meta` and `sync`, and push the repos.

## Release Tags

A published tag never changes. `xian-meta/scripts/protect_tags.py apply` adds a
rule on GitHub to every repo in `release-units.json` that refuses to move or delete
a tag, for administrators too. Run it for a new release repo. `check` shows what is
missing.

## Progressive Disclosure

Root files should let a reader decide where to go next without reading the
whole workspace.

- start from `xian-meta/docs/WORKSPACE.md` for sibling-repo orientation
- read the owning repo's `AGENTS.md` before editing
- read the owning repo's `README.md` for public/current behavior
- use `docs/ARCHITECTURE.md` for component boundaries and dependency direction
- use `docs/BACKLOG.md` for open follow-ups and links to deeper notes
- use `xian-meta` only for shared cross-repo contracts and standards

## Root README Standard

Every root `README.md` serves a person who is evaluating or using the repo.
All repos share the same sections in the same order, so a reader who knows one
repo can find their way in the others. Start from
[README_TEMPLATE.md](README_TEMPLATE.md).

| Section | Required | Content |
| --- | --- | --- |
| Title and summary | yes | the repo name, CI, package and license badges, and one or two short paragraphs: what it is, who uses it, published package names |
| `## Overview` | yes | how the parts fit together, usually with a small diagram, and what neighbouring repos own |
| `## Status` | when it matters | maturity or launch state of a product or protocol |
| `## Quick Start` | yes | requirements, then the shortest path to a working result |
| topic sections | as needed | one section per task or feature, named after it |
| `## Configuration` | when there are settings | a table of settings, defaults and meaning |
| `## Principles` | yes | rules and boundaries that someone changing the repo must know |
| `## Key Directories` | yes | what lives where |
| `## Validation` | yes | the commands to run before a push |
| `## Related Docs` | yes | links to `AGENTS.md`, architecture, backlog and deeper guides |
| `## License` | yes | the license, with any exception, and a link to `LICENSE` |

Writing rules:

- **Describe the repo as it is.** Leave out how it got there. Words such as
  `now`, `old`, `new`, `still` and `no longer` belong in a README only when the
  contrast is needed for safe use.
- **Answer first.** The summary says what the repo is before it says how it
  works. A detail that only matters later goes into its topic section.
- **Keep it readable in one sitting.** Move long reference material to `docs/`
  or the documentation site and link to it.
- **Use absolute links to other repos.** GitHub resolves `../other-repo` inside
  the current repo, so such a link is a 404. Write
  `https://github.com/xian-technology/<repo>`, and link user documentation as
  `https://docs.xian.technology/<page>`.
- **Use absolute links everywhere in a README that a package index shows.** PyPI
  does not resolve relative links, so the root README of a published Python
  package links to its own files with full GitHub URLs.
- **Check what you write.** Every command, path, setting and version must exist.

The docs site repo follows the same standard, but its internal links should
point to `.meta/ARCHITECTURE.md` and `.meta/BACKLOG.md` instead of `docs/`. If
the root README is part of a published docs build, those `.meta/` references may
need to be plain path references instead of markdown links so the build does
not treat them as public-site dead links.

Forks and other exempt repos keep the shape of their upstream README.

## Change Workflow

Every change in a main Xian repo should follow two explicit gates before push:

1. `docs-impact` gate
2. `validation` gate

### Docs-Impact Gate

Before pushing a change, check whether it changes any of these:

- public API shape
- SDK behavior
- CLI behavior or workflow
- node/runtime behavior
- deployment or operator workflow
- monitoring, BDS, snapshots, pruning, or performance surfaces
- contract-author-facing behavior

If yes:

- inspect the relevant section of `xian-docs-web`
- update the docs in the same change set
- treat docs updates as part of the feature/fix, not an optional follow-up

If no docs updates are needed, that should be a deliberate decision, not an omission.

### Validation Gate

Before pushing a change:

- run the preferred local validation commands listed in the repo `AGENTS.md`
- do not push code with known failing validation
- if the change touches multiple repos, validate each changed repo
- if `xian-docs-web` is changed, run its build before push
- if CI checks out sibling repos from floating branches, report resolved
  sibling SHAs in the job summary with
  `xian-meta/scripts/report_workspace_shas.py`

Each repo should expose a clear preferred validation path in `AGENTS.md`.
If a repo lacks one, add it before expanding the repo further.

## Cross-Repo Rule

Use `docs/CODE_GRAPH_WORKFLOW.md` for graph freshness, directed dependency
queries, and source verification across sibling repos.

When a code change in one repo affects public behavior elsewhere, the change is not complete until the impacted repos are updated as needed.

Typical examples:

- behavior change in `xian-abci` may require updates in `xian-py`, `xian-cli`, `xian-stack`, and `xian-docs-web`
- behavior change in `xian-contracting` may require updates in `xian-abci`, `xian-py`, and `xian-docs-web`
- deployment/runtime changes may require updates in `xian-deploy` and `xian-docs-web`

## Folder-Level READMEs

Add a `README.md` to a folder when that folder is an architectural boundary or a likely starting point.

Typical examples:

- `docs/`
- `src/`
- the main package directory
- `tests/`
- `scripts/`
- `docker/`
- `monitoring/`
- `contracts/`
- `networks/`
- `playbooks/`
- `roles/`
- `workloads/`

Do not add `README.md` to every small utility folder.

## Folder README Content

Start from [FOLDER_README_TEMPLATE.md](FOLDER_README_TEMPLATE.md). Each folder
README should stay short and answer four questions:

1. What does this folder own? (`## Purpose`)
2. What are the important files or subfolders? (`## Contents`)
3. What should not be changed casually? (`## Notes`)
4. Where should a reader go next? (`## Next`)

Leave out a section that has nothing to say. A README that is the front page of
a published package, a contract, an example app or a deployment role is a guide
of its own: it keeps the sections its readers need, and follows the writing
rules above.

## Numbers In User Interfaces

Inside, a decimal always has a point: in contract arguments, API requests,
storage and logs. What people see and type follows the language of the
interface, not that of their browser or phone.

All interfaces are English today, so:

- Show a point for decimals and a comma between thousands. Name the language
  (`toLocaleString("en-US")`); without it a German browser writes 1,234 as
  "1.234".
- Turn a comma typed into a decimal field into a point at once. Many phone
  keyboards for numbers have only a comma. Web pages call
  `typeCommasAsPoints(document)` of `@xian-tech/client` and mark the field with
  `inputmode="decimal"`, or with `data-decimal` when it can be negative, because
  that keyboard has no minus on an iPhone. Do not use `type="number"` for
  decimals: it follows the browser's language.
- Refuse a comma that was pasted, with the text of `NO_COMMAS`. Never convert it:
  "1,000" can mean a thousand.

An interface that gets a second language has to switch three things together:
what it shows, what it accepts while typing, and what it refuses when pasted. In
German "1.000" is a thousand and "1,5" is one and a half.

## Naming Guidance

Use stable names for recurring note types:

- `ARCHITECTURE.md`
- `BACKLOG.md`
- `README.md`
- `AGENTS.md`

Keep special-purpose notes when they carry real value, but link them from `BACKLOG.md` instead of leaving them as disconnected one-off files.
