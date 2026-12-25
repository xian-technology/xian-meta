#!/usr/bin/env python3
"""Pin the GitHub actions of all repositories to the commits in action-pins.json."""

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINS = ROOT / "action-pins.json"
GITHUB = "https://github.com/"
OWN = "xian-technology/"
USES = re.compile(
    r"""^([ -]*uses: +)["']?([^\s"'@#]+)(?:@[^\s"']+)?["']?[ \t]*(?:#.*)?$""", re.MULTILINE
)


def rewrite(text: str, pins: dict) -> tuple[str, list[str]]:
    """The workflow with every action pinned, and the actions without a pin."""
    unknown = []

    def pin(match: re.Match) -> str:
        start, action = match.groups()
        if action.startswith("./"):
            return match[0]
        name = action if "://" in action else "/".join(action.split("/")[:2])
        if name not in pins:
            unknown.append(name)
            return match[0]
        return f"{start}{action}@{pins[name]['sha']} # {pins[name]['track']}"

    return USES.sub(pin, text), unknown


def workflows(root: Path) -> list[Path]:
    """The workflows and actions of every repository that follows our conventions."""
    repos = json.loads((ROOT / "workspace-repos.json").read_text())["repos"]
    exempt = {repo["name"] for repo in repos if repo["tier"] == "exempt"}
    return [
        path
        for path in sorted(root.glob("*/.github/**/*.y*ml"))
        if path.relative_to(root).parts[0] not in exempt
    ]


def apply(root: Path, pins: dict, write: bool) -> list[str]:
    errors = []
    for path in workflows(root):
        name, text = path.relative_to(root), path.read_text()
        pinned, unknown = rewrite(text, pins)
        errors += [f"{name}: {action} is not in {PINS.name}" for action in unknown]
        if pinned == text:
            continue
        if write:
            path.write_text(pinned)
            print(f"Pinned {name}")
        else:
            errors.append(f"{name}: not pinned as in {PINS.name}, run action_pins.py sync")
    return errors


def resolve(name: str, track: str) -> str | None:
    """The commit a tag or branch points to now."""
    refs = [f"refs/tags/{track}^{{}}", f"refs/tags/{track}", f"refs/heads/{track}"]
    listed = subprocess.run(
        ["git", "ls-remote", f"{GITHUB}{name}", *refs], check=True, capture_output=True, text=True
    ).stdout
    found = {ref: sha for sha, ref in (line.split("\t") for line in listed.splitlines())}
    return next((found[ref] for ref in refs if ref in found), None)


def update(pins: dict, names: list[str]) -> list[str]:
    """Move pins to the current commits. Our own actions move only when named."""
    errors = []
    for name in names or [name for name in pins if not name.startswith(OWN)]:
        pin = pins[name]
        sha = resolve(name, pin["track"])
        if sha is None:
            errors.append(f"{name} has no {pin['track']}")
        elif sha != pin["sha"]:
            print(f"{name} {pin['sha'][:8]} -> {sha[:8]}")
            pin["sha"] = sha
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("check", "Report every action that is not pinned as listed."),
        ("sync", "Write the listed commits into every workflow."),
        ("update", "Look up the current commits. Run sync afterwards."),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("--workspace-root", type=Path, default=ROOT.parent)
        if name == "update":
            command.add_argument("names", nargs="*", help="Default: all but our own actions.")
    args = parser.parse_args()
    pins = json.loads(PINS.read_text())
    if args.command == "update":
        errors = update(pins, args.names)
        PINS.write_text(json.dumps(pins, indent=2) + "\n")
    else:
        errors = apply(args.workspace_root, pins, write=args.command == "sync")
    for error in errors:
        print(error)
    if args.command != "update" and not errors:
        print("Every action is pinned")
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
