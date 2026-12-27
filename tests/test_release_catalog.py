import contextlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location("catalog", ROOT / "scripts/check_release_catalog.py")
catalog = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(catalog)

WORKFLOW = """on:
  push:
    tags:
      - "{tag}"
jobs:
  x:
    steps:
      - uses: xian-technology/xian-meta/.github/actions/check-release@abc
      - uses: xian-technology/xian-meta/.github/actions/github-release@abc
"""
CHANGELOG = "# Changelog\n\n## Unreleased\n"


def unit(name, **fields):
    return {
        "name": name,
        "repo": name,
        "tag_prefix": "v",
        "workflow": "release.yml",
        "pypi": {"project": f"xian-tech-{name}", "environment": "pypi"},
        **fields,
    }


class ReleaseCatalogTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.checkout("sdk")
        self.checkout("node", dependencies=["xian-tech-sdk[hd]>=1,<2", "requests"])
        self.data = {
            "core": [unit("sdk"), unit("node", after=["sdk"])],
            "apps": [],
            "consumers": [],
        }

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def checkout(self, name, dependencies=()):
        self.write(f"{name}/.github/workflows/release.yml", WORKFLOW.format(tag="v*"))
        self.write(
            f"{name}/pyproject.toml",
            f'[project]\nname = "xian-tech-{name}"\ndependencies = {json.dumps(dependencies)}\n',
        )

        self.write(f"{name}/CHANGELOG.md", CHANGELOG)

    def errors(self):
        return catalog.check(self.root, self.data)

    def assert_error(self, text):
        errors = self.errors()
        self.assertEqual(len(errors), 1, errors)
        self.assertIn(text, errors[0])

    def test_a_complete_catalog_passes(self):
        self.assertEqual(self.errors(), [])

    def test_a_release_workflow_missing_from_the_catalog_is_an_error(self):
        self.write("art/.github/workflows/release-client.yml", WORKFLOW.format(tag="client-v*"))
        self.assert_error("art: release-client.yml publishes client-v* tags")

    def test_a_unit_without_a_workflow_is_an_error(self):
        (self.root / "sdk/.github/workflows/release.yml").unlink()
        self.assert_error("sdk: release.yml does not publish v* tags")

    def test_a_workflow_without_a_github_release_is_an_error(self):
        text = WORKFLOW.format(tag="v*").replace("actions/github-release@", "actions/other@")
        self.write("sdk/.github/workflows/release.yml", text)
        self.assert_error("sdk: release.yml does not use github-release")

    def test_a_workflow_that_ignores_the_changelog_is_an_error(self):
        text = WORKFLOW.format(tag="v*").replace("actions/check-release@", "actions/other@")
        self.write("sdk/.github/workflows/release.yml", text)
        self.assert_error("sdk: release.yml does not use check-release")

    def test_a_missing_changelog_is_an_error(self):
        (self.root / "sdk/CHANGELOG.md").unlink()
        self.assert_error("sdk: CHANGELOG.md is missing")

    def test_a_malformed_changelog_is_an_error(self):
        self.write("sdk/CHANGELOG.md", CHANGELOG + "\n### Improved\n\n- Speed.\n")
        self.assert_error("sdk: CHANGELOG.md: Unreleased: Improved is none of")

    def publish(self, *tags):
        """Give sdk an origin that has these tags. The checkout has none, as in the CI."""
        origin = self.root / ".origins/sdk"
        for arguments in (
            ["init", "-q", str(origin)],
            ["-C", str(origin), "-c", "user.name=x", "-c", "user.email=x@x", "commit"]
            + ["-q", "--allow-empty", "-m", "x"],
            *(["-C", str(origin), "tag", tag] for tag in tags),
            ["init", "-q", str(self.root / "sdk")],
            ["-C", str(self.root / "sdk"), "remote", "add", "origin", str(origin)],
        ):
            subprocess.run(["git", *arguments], check=True)

    def test_an_entry_above_a_prepared_version_is_an_error(self):
        entry = "\n### Fixed\n\n- Speed.\n"
        prepared = "\n## 1.4.0 - 2026-12-26\n\n### Fixed\n\n- Size.\n"
        self.publish("v1.3.0", "other-v1.4.0", "v1.4.0-beta.1")
        self.write("sdk/CHANGELOG.md", CHANGELOG + entry + prepared)
        self.assert_error("sdk: CHANGELOG.md: 1.4.0 is prepared, move the new entries into its")
        self.write("sdk/CHANGELOG.md", CHANGELOG + prepared)
        self.assertEqual(self.errors(), [])
        self.write("sdk/CHANGELOG.md", CHANGELOG + entry)
        self.assertEqual(self.errors(), [])

    def test_an_entry_above_a_released_version_is_the_next_release(self):
        self.publish("v1.4.0")
        released = "\n### Fixed\n\n- Speed.\n\n## 1.4.0 - 2026-12-26\n\n### Fixed\n\n- Size.\n"
        self.write("sdk/CHANGELOG.md", CHANGELOG + released)
        self.assertEqual(self.errors(), [])
        shutil.rmtree(self.root / ".origins")
        self.assert_error("sdk: CHANGELOG.md: cannot read the tags of origin")

    def test_a_package_inside_a_repository_has_its_own_changelog(self):
        self.write("sdk/client/pyproject.toml", '[project]\nname = "xian-tech-sdk"\n')
        self.data["core"][0]["paths"] = ["client/"]
        self.assert_error("sdk: client/CHANGELOG.md is missing")

    def test_a_wrong_project_name_is_an_error(self):
        self.data["core"][0]["pypi"]["project"] = "xian-tech-other"
        self.assertIn("sdk: xian-tech-other is not a package of this unit", self.errors())

    def test_npm_packages_are_found_below_the_unit(self):
        del self.data["core"][0]["pypi"]
        self.data["core"][0]["npm"] = ["@xian-tech/types"]
        self.data["core"][1]["after"] = ["sdk"]
        self.assert_error("sdk: @xian-tech/types is not a package of this unit")
        self.write("sdk/packages/types/package.json", '{"name": "@xian-tech/types"}')
        self.assertEqual(self.errors(), [])

    def test_a_core_dependency_missing_from_after_is_an_error(self):
        self.data["core"][1]["after"] = []
        self.assert_error("node: installs xian-tech-sdk, so sdk belongs in after")

    def test_a_core_crate_built_into_a_unit_missing_from_after_is_an_error(self):
        self.write("sdk/Cargo.toml", '[package]\nname = "sdk"\n')
        self.write("linter/Cargo.toml", '[dependencies]\nsdk = { git = "https://x", rev = "a" }\nserde = "1"\n')
        self.checkout("linter")
        self.data["core"].append(unit("linter"))
        self.assert_error("linter: builds in sdk, so sdk belongs in after")
        self.data["core"][-1]["after"] = ["sdk"]
        self.assertEqual(self.errors(), [])

    def test_a_crate_of_the_same_repository_needs_no_order(self):
        self.write("sdk/vm/Cargo.toml", '[dependencies]\nsdk = { path = ".." }\n')
        self.write("sdk/vm/pyproject.toml", '[project]\nname = "xian-tech-vm"\n')
        self.write("sdk/vm/CHANGELOG.md", CHANGELOG)
        self.data["core"].append(unit("vm", repo="sdk", paths=["vm/"]))
        self.assertEqual(self.errors(), [])

    def test_a_dependency_through_another_unit_is_enough(self):
        self.checkout("cli", dependencies=["xian-tech-sdk"])
        self.data["core"].append(unit("cli", after=["node"]))
        self.assertEqual(self.errors(), [])

    def test_core_units_are_listed_after_what_they_need(self):
        self.data["core"].reverse()
        self.assertIn("node: after names sdk, which is not listed before it", self.errors())

    def test_an_absent_checkout_is_skipped(self):
        self.data["apps"].append(unit("private"))
        self.assertEqual(self.errors(), [])
        self.assertEqual(catalog.absent(self.root, self.data), ["private"])

    def test_the_command_reports_errors_and_absent_checkouts(self):
        self.data["apps"].append(unit("private"))
        self.write("meta/release-units.json", json.dumps(self.data))

        def run():
            argv = ["check_release_catalog.py", "--workspace-root", str(self.root)]
            output = io.StringIO()
            with (
                patch.object(catalog, "ROOT", self.root / "meta"),
                patch("sys.argv", argv),
                contextlib.redirect_stdout(output),
            ):
                return catalog.main(), output.getvalue().splitlines()

        absent = "Not checked, no checkout: private"
        self.assertEqual(run(), (0, [absent, "The release catalog matches the workspace"]))
        (self.root / "sdk/.github/workflows/release.yml").unlink()
        self.assertEqual(run(), (1, [absent, "sdk: release.yml does not publish v* tags"]))

    def test_the_real_catalog_names_only_workspace_repos(self):
        real = json.loads((ROOT / "release-units.json").read_text())
        repos = {
            repo["name"]
            for repo in json.loads((ROOT / "workspace-repos.json").read_text())["repos"]
        }
        units = [*real["core"], *real["apps"]]
        self.assertLessEqual({entry["repo"] for entry in units} | set(real["consumers"]), repos)
        names = [entry["name"] for entry in units]
        self.assertEqual(len(names), len(set(names)))


if __name__ == "__main__":
    unittest.main()
