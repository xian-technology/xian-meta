#!/usr/bin/env python3
"""The release steps that all repositories share. The actions in .github/actions run them."""

import argparse
import base64
import fnmatch
import glob
import hashlib
import json
import os
import re
import secrets
import subprocess
import tarfile
import tomllib
from pathlib import Path

import changelog


class StepError(ValueError):
    pass


def version_of(tag: str) -> str:
    """The version in a tag such as v1.2.3 or compiler-core-v1.2.3."""
    return re.sub(r"^(.*-)?v", "", tag)


def python_version(version: str) -> str:
    """How Python writes a version: 1.2.3-rc.1 becomes 1.2.3rc1."""
    base, _, prerelease = version.partition("-")
    return base + prerelease.replace("alpha", "a").replace("beta", "b").replace(".", "")


def call(*command: str) -> str:
    """The output of a command that has to succeed. What it says goes to the log."""
    result = subprocess.run(command, stdout=subprocess.PIPE, text=True)
    if result.returncode:
        raise StepError(f"{' '.join(command[:3])} failed: {result.stdout.strip()}")
    return result.stdout.strip()


def lookup(*command: str) -> str | None:
    """The output of a command that fails when there is nothing to find."""
    result = subprocess.run(command, capture_output=True, text=True)
    return None if result.returncode else result.stdout.strip()


def require_main(directory: Path) -> None:
    commit = call("git", "-C", str(directory), "rev-parse", "HEAD")
    repository = os.environ["GITHUB_REPOSITORY"]
    state = call("gh", "api", f"repos/{repository}/compare/main...{commit}", "--jq", ".status")
    if state not in ("behind", "identical"):
        raise StepError(f"commit {commit} is not on main")


def require_version(file: Path, version: str) -> None:
    if file.suffix == ".toml":
        found = tomllib.loads(file.read_text())["project"]["version"]
        matches = found in (version, python_version(version))
    else:
        found = json.loads(file.read_text())["version"]
        matches = found == version
    if not matches:
        raise StepError(f"{file} has version {found}, expected {version}")


def check(tag: str, file: Path, versions: list[Path]) -> None:
    """Accept the source of a release and set the step output `notes`."""
    require_main(file.parent)
    for path in versions:
        require_version(path, version_of(tag))
    # A tag from before the changelog can still be published again.
    notes = changelog.notes(file.read_text(), version_of(tag)) if file.is_file() else ""
    end = secrets.token_hex(16)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        output.write(f"notes<<{end}\n{notes}{end}\n")


def artifact_name(path: Path) -> str:
    if not path.is_file():
        raise StepError(f"not a file: {path}")
    return path.name


def check_dist(tag: str, directory: Path, name: str) -> None:
    """Accept one source archive and the wheels of a Python package, and nothing else."""
    prefix = f"{re.sub(r'[-_.]+', '_', name).lower()}-{python_version(version_of(tag))}"
    files = {artifact_name(path) for path in directory.iterdir() if not path.name.startswith(".")}
    if not files:
        raise StepError(f"no files in {directory}")
    source = f"{prefix}.tar.gz"
    wheels = set(fnmatch.filter(files, f"{prefix}-*.whl"))
    if other := files - wheels - {source}:
        raise StepError(f"not part of {name} {version_of(tag)}: {', '.join(sorted(other))}")
    if source not in files:
        raise StepError(f"no source archive {source}")
    if not wheels:
        raise StepError(f"no wheel for {source}")


def read_npm(file: Path) -> tuple[str, str]:
    with tarfile.open(file) as archive:
        package = json.load(archive.extractfile("package/package.json"))
    return package["name"], package["version"]


def npm_files(directory: Path, names: list[str], version: str) -> list[tuple[str, Path]]:
    archives = list(directory.glob("*.tgz"))
    files = {read_npm(path): path for path in archives}
    if len(files) != len(archives) or len(names) != len(set(names)):
        raise StepError("duplicate npm package in release inputs")
    expected = [(name, version) for name in names]
    if files.keys() != set(expected):
        found = ", ".join(sorted("@".join(package) for package in files))
        raise StepError(f"expected {', '.join(names)} at {version}, found: {found}")
    return [("@".join(package), files[package]) for package in expected]


def publish_npm(tag: str, directory: Path, names: list[str]) -> None:
    """Publish exactly these packages in this order. One that is live already is kept."""
    version = version_of(tag)
    pending = []
    for label, file in npm_files(directory, names, version):
        digest = hashlib.sha512(file.read_bytes()).digest()
        live = lookup("npm", "view", label, "dist.integrity")
        if live is None:
            pending.append(file)
        elif live != f"sha512-{base64.b64encode(digest).decode()}":
            raise StepError(f"the published {label} differs from {file.name}")
        else:
            print(f"{label} is live already")
    channel = "beta" if "-" in version else "latest"
    for file in pending:
        options = ("--provenance", "--access", "public")
        call("npm", "publish", str(file.absolute()), *options, "--tag", channel)


def expand(patterns: list[str]) -> list[Path]:
    files = {}
    for pattern in patterns:
        found = sorted(glob.glob(pattern))
        if not found:
            raise StepError(f"no file matches {pattern}")
        for path in map(Path, found):
            name = artifact_name(path)
            if name in files:
                raise StepError(f"duplicate GitHub asset name: {name}")
            files[name] = path
    return list(files.values())


def missing_assets(release: dict, files: list[Path]) -> list[Path]:
    """The files a release lacks. A file that is published already has to be the same."""
    digests = {asset["name"]: asset["digest"] for asset in release["assets"]}
    for file in files:
        digest = f"sha256:{hashlib.sha256(file.read_bytes()).hexdigest()}"
        if digests.get(file.name, digest) != digest:
            raise StepError(f"the published {file.name} differs")
    return [file for file in files if file.name not in digests]


def publish_github(tag: str, name: str, patterns: list[str]) -> None:
    """Create the GitHub release of a tag, or complete it after a broken run."""
    files = expand(patterns)
    repository = ("--repo", os.environ["GITHUB_REPOSITORY"])
    existing = lookup("gh", "release", "view", tag, *repository, "--json", "assets,isDraft")
    if existing is None:
        title = ("--title", f"{name} {version_of(tag)}")
        notes = ("--notes", os.environ["RELEASE_NOTES"], "--generate-notes")
        flags = ["--prerelease"] if "-" in version_of(tag) else []
        options = (*repository, "--verify-tag", *title, *notes, *flags)
        call("gh", "release", "create", tag, *map(str, files), *options)
        return
    release = json.loads(existing)
    if missing := missing_assets(release, files):
        call("gh", "release", "upload", tag, *map(str, missing), *repository)
    if release["isDraft"]:
        call("gh", "release", "edit", tag, "--draft=false", *repository)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for name, run, *arguments in (
        ("check", check, ("file", Path, None), ("versions", Path, "*")),
        ("dist", check_dist, ("directory", Path, None), ("name", str, None)),
        ("npm", publish_npm, ("directory", Path, None), ("names", str, "+")),
        ("github", publish_github, ("name", str, None), ("patterns", str, "*")),
    ):
        command = commands.add_parser(name, help=run.__doc__)
        command.add_argument("tag")
        for argument, kind, count in arguments:
            command.add_argument(argument, type=kind, nargs=count)
        command.set_defaults(run=run)
    arguments = vars(parser.parse_args())
    try:
        arguments.pop("run")(**arguments)
    except (StepError, changelog.ChangelogError) as error:
        print(f"::error::{error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
