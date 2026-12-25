#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path


def load_manifest(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def repo_url(organization: str, repo: dict) -> str:
    if "url" in repo:
        return repo["url"]
    slug = repo.get("slug") or repo["name"]
    return f"https://github.com/{organization}/{slug}.git"


def skip_reason(repo: dict, include_exempt: bool) -> str | None:
    if repo.get("tier") == "exempt":
        return None if include_exempt else "exempt"
    return None if repo.get("clone_by_default", True) else "clone_by_default=false"


def clone(command: list[str]) -> bool:
    """A repo without access fails here instead of asking for a password."""
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.run(command, check=False, env=env).returncode == 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Clone missing Xian sibling repos into the expected workspace layout."
    )
    parser.add_argument(
        "--workspace-root",
        default=str(Path(__file__).resolve().parents[2]),
        help="Directory that should contain the sibling repos",
    )
    parser.add_argument(
        "--manifest",
        default=str(Path(__file__).resolve().parents[1] / "workspace-repos.json"),
        help="Path to workspace-repos.json",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print clone commands without running them",
    )
    parser.add_argument(
        "--include-exempt",
        action="store_true",
        help="Include exempt repos such as forked upstream integrations",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    workspace_root = Path(args.workspace_root).resolve()
    manifest = load_manifest(Path(args.manifest).resolve())
    organization = manifest["organization"]

    if not args.dry_run:
        workspace_root.mkdir(parents=True, exist_ok=True)

    failed = []
    for repo in manifest.get("repos", []):
        name = repo["name"]
        if reason := skip_reason(repo, args.include_exempt):
            print(f"skip {name}: {reason}")
            continue

        target = workspace_root / name
        if target.exists():
            print(f"ok   {name}: already exists")
            continue

        command = ["git", "clone", repo_url(organization, repo), str(target)]
        if args.dry_run:
            print("dry  " + " ".join(command))
            continue

        print(f"clone {name}", flush=True)
        if not clone(command):
            failed.append(name)

    if failed:
        print(f"Not cloned: {', '.join(failed)}. A private repo needs access.")
    return bool(failed)


if __name__ == "__main__":
    raise SystemExit(main())
