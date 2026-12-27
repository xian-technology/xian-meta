#!/usr/bin/env python3
"""Check release-units.json against the packages and release workflows it describes."""

import argparse
import json
import re
import subprocess
import tomllib
from pathlib import Path

import changelog

ROOT = Path(__file__).resolve().parents[1]
TAG = re.compile(r"""^ +- ["']?([\w-]*v)\*["']?$""", re.MULTILINE)
SHARED = "xian-technology/xian-meta/.github/actions/"
MANIFESTS = ("pyproject.toml", "package.json", "npm/package.json", "packages/*/package.json")


def units(data: dict) -> list[dict]:
    return [*data["core"], *data["apps"]]


def names(unit: dict) -> set[str]:
    """The registry packages one unit publishes."""
    python = [unit["pypi"]["project"]] if "pypi" in unit else []
    return {*python, *unit.get("npm", ())}


def read_package(path: Path) -> tuple[str | None, set[str]]:
    """The name of a Python or npm package and the names of what it installs."""
    if path.suffix == ".json":
        package = json.loads(path.read_text())
        return package.get("name"), set(package.get("dependencies", {}))
    project = tomllib.loads(path.read_text()).get("project", {})
    extras = project.get("optional-dependencies", {}).values()
    requirements = [*project.get("dependencies", []), *(item for extra in extras for item in extra)]
    return project.get("name"), {re.match(r"[\w.-]+", item)[0] for item in requirements}


def packages(repo: Path, unit: dict) -> dict[str, set[str]]:
    """The published packages found in a checkout, with their dependencies."""
    roots = [repo / path for path in unit.get("paths", [""])]
    found = dict(
        read_package(path)
        for root in roots
        for pattern in MANIFESTS
        for path in sorted(root.glob(pattern))
    )
    return {name: found[name] for name in names(unit) & found.keys()}


def crates(repo: Path, unit: dict) -> set[str]:
    """The Rust packages built into what a unit publishes."""
    manifests = [repo / path / "Cargo.toml" for path in unit.get("paths", [""])]
    return {
        name
        for path in manifests
        if path.is_file()
        for name in tomllib.loads(path.read_text()).get("dependencies", {})
    }


def workflow_errors(root: Path, unit: dict) -> list[str]:
    path = root / unit["repo"] / ".github/workflows" / unit["workflow"]
    text = path.read_text() if path.is_file() else ""
    if unit["tag_prefix"] not in TAG.findall(text):
        return [f"{unit['name']}: {unit['workflow']} does not publish {unit['tag_prefix']}* tags"]
    return [
        f"{unit['name']}: {unit['workflow']} does not use {action}"
        for action in ("check-release", "github-release")
        if f"{SHARED}{action}@" not in text
    ]


def tagged(repo: Path, tag: str) -> bool:
    """Whether the origin has this tag. The CI checks out no tags, so it is asked itself."""
    command = ["git", "-C", str(repo), "ls-remote", "--exit-code", "origin", f"refs/tags/{tag}"]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode not in (0, 2):  # 2: no such tag
        raise changelog.ChangelogError(f"cannot read the tags of origin: {result.stderr.strip()}")
    return result.returncode == 0


def changelog_errors(root: Path, unit: dict) -> list[str]:
    name = changelog.location(unit.get("paths", ()))
    path = root / unit["repo"] / name
    if not path.is_file():
        return [f"{unit['name']}: {name} is missing"]
    try:
        version = changelog.below_new_entries(path.read_text())
        if version and not tagged(root / unit["repo"], f"{unit['tag_prefix']}{version}"):
            raise changelog.prepared(version)
    except changelog.ChangelogError as error:
        return [f"{unit['name']}: {name}: {error}"]
    return []


def package_errors(root: Path, unit: dict) -> list[str]:
    missing = names(unit) - packages(root / unit["repo"], unit).keys()
    return [f"{unit['name']}: {name} is not a package of this unit" for name in sorted(missing)]


def unlisted_workflows(root: Path, data: dict) -> list[str]:
    known = {(unit["repo"], unit["workflow"], unit["tag_prefix"]) for unit in units(data)}
    return [
        f"{path.parents[2].name}: {path.name} publishes {prefix}* tags, but no release unit does"
        for path in sorted(root.glob("*/.github/workflows/release*.yml"))
        for prefix in TAG.findall(path.read_text())
        if (path.parents[2].name, path.name, prefix) not in known
    ]


def order_errors(root: Path, core: list[dict]) -> list[str]:
    """A core unit is tagged once `after` is live, so `after` covers what it installs and builds in.

    A new version of either releases the unit again. Tagged before it, the unit would be
    planned a second time by an `apply` that continues a stopped one. Crates of the same
    repository are built from the tagged commit itself.
    """
    errors = []
    owners = {name: unit["name"] for unit in core for name in names(unit)}
    homes = {unit["name"]: unit["repo"] for unit in core}
    covered: dict[str, set[str]] = {}
    for unit in core:
        name, after = unit["name"], unit.get("after", [])
        errors += [
            f"{name}: after names {other}, which is not listed before it"
            for other in after
            if other not in covered
        ]
        covered[name] = {name}.union(*(covered.get(other, {other}) for other in after))
        installed = set().union(*packages(root / unit["repo"], unit).values())
        errors += [
            f"{name}: installs {package}, so {owners[package]} belongs in after"
            for package in sorted(installed & owners.keys())
            if owners[package] not in covered[name]
        ]
        errors += [
            f"{name}: builds in {crate}, so {crate} belongs in after"
            for crate in sorted(crates(root / unit["repo"], unit) & homes.keys())
            if homes[crate] != unit["repo"] and crate not in covered[name]
        ]
    return errors


def absent(root: Path, data: dict) -> list[str]:
    return sorted({unit["repo"] for unit in units(data) if not (root / unit["repo"]).is_dir()})


def check(root: Path, data: dict) -> list[str]:
    present = [unit for unit in units(data) if (root / unit["repo"]).is_dir()]
    return [
        *(error for unit in present for error in workflow_errors(root, unit)),
        *(error for unit in present for error in changelog_errors(root, unit)),
        *(error for unit in present for error in package_errors(root, unit)),
        *unlisted_workflows(root, data),
        *order_errors(root, data["core"]),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace-root", type=Path, default=ROOT.parent)
    root = parser.parse_args().workspace_root
    data = json.loads((ROOT / "release-units.json").read_text())
    for repo in absent(root, data):
        print(f"Not checked, no checkout: {repo}")
    errors = check(root, data)
    for error in errors:
        print(error)
    if not errors:
        print("The release catalog matches the workspace")
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
