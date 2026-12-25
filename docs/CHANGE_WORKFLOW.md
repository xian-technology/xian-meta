# Change Workflow

Use this as the practical checklist for changes in the main Xian repos.

## Before Push

### 1. Docs Impact

Ask:

- does this change any public or operator-visible behavior?
- does it change APIs, workflows, semantics, limits, monitoring, or deployment behavior?

If yes:

- inspect the relevant pages in `xian-docs-web`
- update them in the same change set

If no:

- make that a deliberate conclusion, not a skipped step

## 2. Changelog

If users of a package can notice the change, add an entry under `Unreleased` in
its `CHANGELOG.md` in the same commit. The entries set the next version and
become the release notes. [REPO_CONVENTIONS.md](REPO_CONVENTIONS.md#changelog)
has the headings and rules.

## 3. Validation

Run the preferred local validation commands from the repo `AGENTS.md`.

Rules:

- do not push with known failing validation
- if multiple repos changed, validate each changed repo
- if docs changed, build `xian-docs-web`

## 4. Cross-Repo Review

Check whether the behavior change leaks across repo boundaries.

Common examples:

- node/runtime changes -> `xian-docs-web`, `xian-py`, `xian-cli`, `xian-stack`
- contract-engine changes -> `xian-abci`, `xian-py`, `xian-docs-web`
- deployment changes -> `xian-deploy`, `xian-docs-web`

## Goal

The point is not bureaucracy. The point is:

- docs stay current
- pushed code is already validated
- cross-repo drift is reduced

