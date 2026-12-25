# Root README Template

Every repository in the workspace uses this shape for its root `README.md`, so
a reader who knows one repo can find their way in all of them. The rules behind
it are in the [root README standard](REPO_CONVENTIONS.md#root-readme-standard).

Copy the block below, fill it in, and drop the optional sections you do not
need.

~~~md
# <repo-name>

[![CI](https://github.com/xian-technology/<repo>/actions/workflows/validate.yml/badge.svg)](https://github.com/xian-technology/<repo>/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

`<repo-name>` is <what it is, in one sentence>. <Who uses it and for what.>

<Published package names, if any, and where the user documentation is.>

## Overview

<A small diagram, then what this repo owns and which repos it works with.>

## Quick Start

You need <tools and sibling checkouts>.

```bash
<the shortest path to a working result>
```

## <Topic>

<One section per task or feature a user comes for.>

## Configuration

| Setting | Default | Meaning |
| --- | --- | --- |
| `NAME` | `value` | what it changes |

## Principles

- **<Rule>.** <What it means for someone who changes this repo.>

## Key Directories

- `path/` — what lives here

## Validation

```bash
<preferred local validation commands>
```

## Related Docs

- [AGENTS.md](AGENTS.md) — guidance for AI agents and contributors
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — components and dependency direction
- [docs/BACKLOG.md](docs/BACKLOG.md) — open work and follow-ups

## License

MIT, see [LICENSE](LICENSE).
~~~

## Checklist

- The first sentence makes sense to someone who has never heard of the repo.
- The quick start works when it is copied as it is, and says what it needs.
- Every path, command, setting and version in the text exists in the repo.
- Links to other repos start with `https://github.com/xian-technology/`.
- Long reference material is in `docs/` or on the documentation site.
