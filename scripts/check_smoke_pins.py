#!/usr/bin/env python3
"""Refuse a checkout that is older than the last release of its repository.

The nightly run of cross-repo-smoke.yml tests pinned commits. Without this check it
stays green on old code when nobody moves the pins after a release.
"""

import argparse
import subprocess
from pathlib import Path


def git(repo: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *arguments], capture_output=True, text=True)


def last_release(repo: Path) -> str | None:
    tags = git(repo, "tag", "--list", "v*", "--sort=-version:refname").stdout.split()
    return next((tag for tag in tags if "-" not in tag), None)


def error(repo: Path, tag: str | None) -> str | None:
    if tag is None:
        return f"{repo.name}: no release tag, the checkout needs the whole history"
    if git(repo, "merge-base", "--is-ancestor", tag, "HEAD").returncode:
        return f"{repo.name}: the pinned commit is older than {tag}, move the pin in this workflow"
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repos", nargs="+", type=Path)
    failed = False
    for repo in parser.parse_args().repos:
        tag = last_release(repo)
        problem = error(repo, tag)
        failed |= problem is not None
        print(problem or f"{repo.name} holds its last release, {tag}")
    return failed


if __name__ == "__main__":
    raise SystemExit(main())
