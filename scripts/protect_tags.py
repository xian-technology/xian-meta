#!/usr/bin/env python3
"""Keep every tag of the release repositories from being moved or deleted on GitHub."""

import argparse
import json
import subprocess
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / "release-units.json"
GH = ("gh", "api")
RULESET = {
    "name": "Release tags",
    "target": "tag",
    "enforcement": "active",
    "bypass_actors": [],
    "conditions": {"ref_name": {"include": ["~ALL"], "exclude": []}},
    "rules": [{"type": "deletion"}, {"type": "update"}],
}


class GitHubError(RuntimeError):
    pass


def api(method: str, path: str, body: dict | None = None):
    result = subprocess.run(
        [*GH, "--method", method, path, *(["--input", "-"] if body else [])],
        input=json.dumps(body) if body else None,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise GitHubError(f"{path}: {result.stdout.strip() or result.stderr.strip()}")
    return json.loads(result.stdout)


def read_catalog() -> dict:
    return json.loads(CATALOG.read_text())


def repositories(catalog: dict) -> list[str]:
    return list(dict.fromkeys(unit["repo"] for unit in [*catalog["core"], *catalog["apps"]]))


def protects(ruleset: dict) -> bool:
    """GitHub adds fields of its own, so only ours are compared."""
    same = all(ruleset.get(key) == RULESET[key] for key in RULESET.keys() - {"rules"})
    return same and {rule["type"] for rule in ruleset["rules"]} == {"deletion", "update"}


def protect(repository: str, write: bool) -> bool:
    """Whether the tags are protected, after adding or repairing the ruleset if `write`."""
    path = f"repos/xian-technology/{repository}/rulesets"
    ours = [
        item["id"]
        for item in api("GET", path)
        if (item["name"], item["target"]) == (RULESET["name"], RULESET["target"])
    ]
    if ours and protects(api("GET", f"{path}/{ours[0]}")):
        return True
    if write and ours:
        return protects(api("PUT", f"{path}/{ours[0]}", RULESET))
    return write and protects(api("POST", path, RULESET))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "apply"))
    write = parser.parse_args().command == "apply"
    errors = []
    for repository in repositories(read_catalog()):
        try:
            if not protect(repository, write):
                errors.append(f"{repository}: tags are not protected")
        except GitHubError as error:
            errors.append(f"{repository}: {error}")
    print("\n".join(errors) or "All release tags are protected")
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
