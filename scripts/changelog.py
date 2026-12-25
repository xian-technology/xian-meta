#!/usr/bin/env python3
"""Read a CHANGELOG.md. It decides the next version and holds the release notes."""

import argparse
import datetime
import os
import re
import secrets
from pathlib import Path

UNRELEASED = "Unreleased"
VERSION = re.compile(r"(\d+\.\d+\.\d+) - \d{4}-\d{2}-\d{2}")
# From the smallest change to the largest.
LEVELS = {"Fixed": "patch", "Changed": "minor", "Added": "minor", "Breaking": "major"}
ORDER = ("patch", "minor", "major")


class ChangelogError(ValueError):
    pass


def location(paths) -> str:
    """The changelog of a package that owns `paths` in its repository."""
    return f"{paths[0]}CHANGELOG.md" if paths else "CHANGELOG.md"


def _groups(title: str, body: str) -> list[str]:
    """The headings of one section, checked."""
    before, *parts = re.split(r"^### (.+)\n", body + "\n", flags=re.MULTILINE)
    if before.strip():
        raise ChangelogError(f"{title}: every entry belongs below a heading such as ### Fixed")
    groups = parts[::2]
    for group, entries in zip(groups, parts[1::2]):
        if group not in LEVELS:
            raise ChangelogError(f"{title}: {group} is none of {', '.join(LEVELS)}")
        if not entries.strip():
            raise ChangelogError(f"{title}: {group} has no entry")
    return groups


def _version(title: str) -> str:
    match = VERSION.fullmatch(title)
    if not match:
        raise ChangelogError(f"{title}: expected a title such as 1.2.3 - 2026-12-31")
    return match[1]


def sections(text: str) -> dict[str, str]:
    """The body of each section by version, with Unreleased first."""
    _, *parts = re.split(r"^## (.+)\n", text, flags=re.MULTILINE)
    if parts[:1] != [UNRELEASED]:
        raise ChangelogError(f"the first section has to be ## {UNRELEASED}")
    found = {UNRELEASED: parts[1].strip()}
    for title, body in zip(parts[2::2], parts[3::2]):
        version = _version(title)
        if version in found:
            raise ChangelogError(f"{version} is listed twice")
        found[version] = body.strip()
    for title, body in found.items():
        _groups(title, body)
    return found


def newest(text: str) -> str | None:
    """The latest version with a section of its own."""
    return next((title for title in sections(text) if title != UNRELEASED), None)


def level(text: str, latest: str) -> str | None:
    """How far the unreleased entries raise `latest`. None without any entry."""
    groups = _groups(UNRELEASED, sections(text)[UNRELEASED])
    if not groups:
        return None
    found = max((LEVELS[group] for group in groups), key=ORDER.index)
    # Before 1.0 a breaking change raises the minor version.
    return "minor" if found == "major" and latest.startswith("0.") else found


def release(text: str, version: str, date: str) -> str:
    """Move the unreleased entries under `version`. Doing it again changes nothing."""
    found = sections(text)
    entries = found[UNRELEASED]
    if version in found:
        if entries:
            raise ChangelogError(f"{version} is prepared, move the new entries into its section")
        return text
    if not entries:
        raise ChangelogError(f"nothing under {UNRELEASED}")
    head, rest = text.split(f"## {UNRELEASED}\n", 1)
    return f"{head}## {UNRELEASED}\n\n## {version} - {date}\n{rest}"


def notes(text: str, version: str) -> str:
    """The release notes of a version. A prerelease shows what is unreleased."""
    found = sections(text)
    body = found.get(version) or (found[UNRELEASED] if "-" in version else "")
    if not body:
        raise ChangelogError(f"no section for {version}")
    return body + "\n"


def write_notes(file: Path, tag: str) -> None:
    """Set the step output `notes` in a release workflow."""
    # A tag from before the changelog can still be published again.
    body = notes(file.read_text(), re.sub(r"^(.*-)?v", "", tag)) if file.is_file() else ""
    end = secrets.token_hex(16)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        output.write(f"notes<<{end}\n{body}{end}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, target, text in (
        ("release", "version", "Move the unreleased entries under a version."),
        ("notes", "tag", "Hand the notes of a tag to a release workflow."),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("target", metavar=target)
        command.add_argument("--file", type=Path, default=Path("CHANGELOG.md"))
    args = parser.parse_args()
    try:
        if args.command == "notes":
            write_notes(args.file, args.target)
        else:
            today = datetime.date.today().isoformat()
            args.file.write_text(release(args.file.read_text(), args.target, today))
    except ChangelogError as error:
        prefix = "::error::" if args.command == "notes" else ""
        print(f"{prefix}{args.file}: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
