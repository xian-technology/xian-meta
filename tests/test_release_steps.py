import base64
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location("release_steps", ROOT / "scripts/release_steps.py")
steps = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(steps)

# Stands in for gh and npm. It records each call and answers from replies.json.
FAKE = """#!{python}
import json, sys
from pathlib import Path
home = Path(__file__).parent
call = [Path(__file__).name, *sys.argv[1:]]
with (home / "calls").open("a") as calls:
    calls.write(json.dumps(call) + "\\n")
for words, code, text in json.loads((home / "replies.json").read_text()):
    if all(word in " ".join(call) for word in words.split()):
        print(text)
        raise SystemExit(code)
"""
CHANGELOG = """# Changelog

## Unreleased

### Added

- Next.

## 1.4.0 - 2026-12-22

### Fixed

- Refuse a negative amount.
"""


class StepTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        for name in ("gh", "npm"):
            (self.bin / name).write_text(FAKE.format(python=sys.executable))
            (self.bin / name).chmod(0o755)
        self.reply()
        self.output = self.root / "output"
        self.environment = {
            **os.environ,
            "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            "GITHUB_OUTPUT": str(self.output),
            "GITHUB_REPOSITORY": "xian-technology/xian-py",
            "RELEASE_NOTES": "- A change.",
        }

    def reply(self, *replies):
        """Answer a call that has all these words with this exit code and text."""
        (self.bin / "replies.json").write_text(json.dumps(replies))

    def calls(self, *words):
        file = self.bin / "calls"
        calls = (
            [json.loads(line) for line in file.read_text().splitlines()] if file.exists() else []
        )
        return [call for call in calls if all(word in call for word in words)]

    def run_step(self, *arguments):
        printed = io.StringIO()
        with (
            patch("sys.argv", ["release_steps.py", *map(str, arguments)]),
            patch.dict(os.environ, self.environment),
            contextlib.redirect_stdout(printed),
        ):
            return steps.main(), printed.getvalue()

    def assert_refused(self, message, *arguments):
        status, printed = self.run_step(*arguments)
        self.assertEqual(status, 1)
        self.assertIn("::error::", printed)
        self.assertIn(message, printed)

    def run_action(self, name, **inputs):
        action = ROOT / ".github/actions" / name
        script = (action / "action.yml").read_text().split("      run: ")[1]
        # A runner may have a different Python first on PATH.
        runner = self.bin / "python3"
        runner.write_text("#!/bin/sh\nexit 1\n")
        runner.chmod(0o755)
        environment = {**self.environment, "GITHUB_ACTION_PATH": str(action), "PYTHON": sys.executable, **inputs}
        subprocess.run(["bash", "-c", script], env=environment, check=True, capture_output=True)


class CommandTests(StepTests):
    def test_a_call_without_a_step_is_refused(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.run_step()


class CheckTests(StepTests):
    def setUp(self):
        super().setUp()
        self.source = self.root / "source"
        self.source.mkdir()
        self.file = self.source / "CHANGELOG.md"
        self.file.write_text(CHANGELOG)
        git = ["git", "-C", self.source, "-c", "user.name=x", "-c", "user.email=x@example.com"]
        for command in (["init", "-q"], ["add", "."], ["commit", "-q", "-m", "x"]):
            subprocess.run([*git, *command], check=True)
        self.commit = subprocess.run(
            [*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True
        ).stdout.strip()
        self.reply(["compare", 0, "behind"])

    def test_it_hands_the_notes_of_the_tag_to_the_workflow(self):
        for tag in ("v1.4.0", "compiler-core-v1.4.0"):
            self.output.write_text("earlier=1\n")
            self.assertEqual(self.run_step("check", tag, self.file)[0], 0)
            earlier, first, *lines, last = self.output.read_text().splitlines()
            self.assertEqual(earlier, "earlier=1")
            self.assertEqual(first, f"notes<<{last}")
            self.assertEqual("\n".join(lines), "### Fixed\n\n- Refuse a negative amount.")

    def test_a_tag_without_a_section_is_refused(self):
        self.assert_refused("no section for 9.9.9", "check", "v9.9.9", self.file)

    def test_a_tag_from_before_the_changelog_has_empty_notes(self):
        self.file.unlink()
        self.assertEqual(self.run_step("check", "v0.1.0", self.file)[0], 0)
        self.assertRegex(self.output.read_text(), r"^notes<<(\S+)\n\1\n$")

    def test_the_commit_has_to_be_on_main(self):
        for state in ("behind", "identical"):
            self.reply(["compare", 0, state])
            self.assertEqual(self.run_step("check", "v1.4.0", self.file)[0], 0)
        endpoint = f"repos/xian-technology/xian-py/compare/main...{self.commit}"
        self.assertEqual(len(self.calls("gh", "api", endpoint)), 2)
        self.output.unlink()
        for state in ("ahead", "diverged"):
            self.reply(["compare", 0, state])
            self.assert_refused("is not on main", "check", "v1.4.0", self.file)
        self.assertFalse(self.output.exists())

    def test_a_failed_lookup_is_no_approval(self):
        self.reply(["compare", 1, "behind"])
        self.assert_refused("gh api", "check", "v1.4.0", self.file)

    def test_every_version_file_has_to_match_the_tag(self):
        project = self.source / "pyproject.toml"
        package = self.source / "package.json"
        project.write_text('[project]\nname = "x"\nversion = "1.4.0"\n')
        package.write_text('{"version": "1.4.0"}')
        arguments = ("check", "v1.4.0", self.file, project, package)
        self.assertEqual(self.run_step(*arguments)[0], 0)
        package.write_text('{"version": "1.3.9"}')
        self.assert_refused("package.json has version 1.3.9, expected 1.4.0", *arguments)
        project.write_text('[project]\nname = "x"\nversion = "1.3.8"\n')
        package.write_text('{"version": "1.4.0"}')
        self.assert_refused("pyproject.toml has version 1.3.8, expected 1.4.0", *arguments)

    def test_a_python_project_may_spell_a_prerelease_its_own_way(self):
        project = self.source / "pyproject.toml"
        for version in ("1.5.0-rc.2", "1.5.0rc2"):
            project.write_text(f'[project]\nname = "x"\nversion = "{version}"\n')
            arguments = ("check", "v1.5.0-rc.2", self.file, project)
            self.assertEqual(self.run_step(*arguments)[0], 0, version)
        self.assertIn("- Next.", self.output.read_text())

    def test_the_action_runs_the_step(self):
        (self.source / "package.json").write_text('{"version": "1.4.0"}')
        versions = f"{self.source}/package.json\n"
        self.run_action("check-release", TAG="v1.4.0", FILE=str(self.file), VERSIONS=versions)
        self.assertIn("negative amount", self.output.read_text())


class DistTests(StepTests):
    def setUp(self):
        super().setUp()
        self.dist = self.root / "dist"
        self.dist.mkdir()

    def files(self, *names):
        for file in self.dist.iterdir():
            file.unlink()
        for name in names:
            (self.dist / name).write_text("x")

    def test_a_source_archive_and_its_wheels_pass(self):
        for tag, version in (("v1.5.0", "1.5.0"), ("x-v1.5.0-beta.3", "1.5.0b3")):
            prefix = f"xian_tech_vm_core-{version}"
            self.files(
                f"{prefix}.tar.gz",
                f"{prefix}-py3-none-any.whl",
                f"{prefix}-cp314-x.whl",
                ".gitignore",
            )
            self.assertEqual(self.run_step("dist", tag, self.dist, "xian-tech-vm.Core")[0], 0)

    def test_anything_else_is_refused(self):
        source, wheel = "xian_x-1.5.0.tar.gz", "xian_x-1.5.0-py3-none-any.whl"
        for names, message in (
            ([], "no files"),
            ([source], "no wheel"),
            ([wheel], "no source archive"),
            ([source, wheel, "xian_x-1.5.1-py3-none-any.whl"], "xian_x-1.5.1-py3-none-any.whl"),
            ([source, wheel, "xian_y-1.5.0-py3-none-any.whl"], "xian_y-1.5.0-py3-none-any.whl"),
            ([source, wheel, "xian_x-1.5.0.zip"], "xian_x-1.5.0.zip"),
        ):
            with self.subTest(message=message):
                self.files(*names)
                self.assert_refused(message, "dist", "v1.5.0", self.dist, "xian-x")

    def test_a_directory_is_not_a_wheel(self):
        self.files("xian_x-1.5.0.tar.gz")
        (self.dist / "xian_x-1.5.0-py3-none-any.whl").mkdir()
        self.assert_refused("not a file", "dist", "v1.5.0", self.dist, "xian-x")

    def test_the_action_runs_the_step(self):
        self.files("xian_x-1.5.0.tar.gz", "xian_x-1.5.0-py3-none-any.whl")
        self.run_action("check-dist", TAG="v1.5.0", DIRECTORY=str(self.dist), NAME="xian-x")
        with self.assertRaises(subprocess.CalledProcessError):
            self.run_action("check-dist", TAG="v1.5.1", DIRECTORY=str(self.dist), NAME="xian-x")


class NpmTests(StepTests):
    def setUp(self):
        super().setUp()
        self.dist = self.root / "dist"
        self.dist.mkdir()

    def pack(self, name, version="1.5.0"):
        data = json.dumps({"name": name, "version": version}).encode()
        file = self.dist / f"{name.strip('@').replace('/', '-')}-{version}.tgz"
        with tarfile.open(file, "w:gz") as archive:
            entry = tarfile.TarInfo("package/package.json")
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))
        return file

    def integrity(self, file):
        return "sha512-" + base64.b64encode(hashlib.sha512(file.read_bytes()).digest()).decode()

    def test_packages_are_published_in_the_given_order(self):
        client, types = self.pack("@x/client"), self.pack("@x/types")
        self.reply(["view", 1, ""])
        self.assertEqual(self.run_step("npm", "v1.5.0", self.dist, "@x/types", "@x/client")[0], 0)
        self.assertEqual(
            self.calls("publish"),
            [
                [
                    "npm",
                    "publish",
                    str(file),
                    "--provenance",
                    "--access",
                    "public",
                    "--tag",
                    "latest",
                ]
                for file in (types, client)
            ],
        )

    def test_a_prerelease_does_not_become_the_default(self):
        self.pack("@x/types", "1.5.0-rc.1")
        self.reply(["view", 1, ""])
        self.assertEqual(self.run_step("npm", "v1.5.0-rc.1", self.dist, "@x/types")[0], 0)
        self.assertEqual(self.calls("publish")[0][-2:], ["--tag", "beta"])

    def test_a_second_run_leaves_a_published_package_alone(self):
        client, types = self.pack("@x/client"), self.pack("@x/types")
        self.reply(["view @x/types@1.5.0", 0, self.integrity(types)], ["view", 1, ""])
        self.assertEqual(self.run_step("npm", "v1.5.0", self.dist, "@x/types", "@x/client")[0], 0)
        self.assertEqual([call[2] for call in self.calls("publish")], [str(client)])

    def test_a_published_package_with_other_content_is_refused(self):
        self.pack("@x/types")
        self.reply(["view", 0, "sha512-other"])
        self.assert_refused("@x/types@1.5.0 differs", "npm", "v1.5.0", self.dist, "@x/types")
        self.assertEqual(self.calls("publish"), [])

    def test_duplicate_tarballs_or_names_are_ambiguous(self):
        types = self.pack("@x/types")
        self.reply(["view", 1, ""])
        self.assert_refused(
            "duplicate", "npm", "v1.5.0", self.dist, "@x/types", "@x/types"
        )
        (self.dist / "stale.tgz").write_bytes(types.read_bytes())
        self.assert_refused("duplicate", "npm", "v1.5.0", self.dist, "@x/types")
        self.assertEqual(self.calls(), [])

    def test_a_conflict_in_the_last_package_stops_the_whole_batch(self):
        self.pack("@x/types")
        self.pack("@x/client")
        self.reply(["view @x/client@1.5.0", 0, "sha512-other"], ["view", 1, ""])
        self.assert_refused(
            "@x/client@1.5.0 differs", "npm", "v1.5.0", self.dist, "@x/types", "@x/client"
        )
        self.assertEqual(self.calls("publish"), [])

    def test_nothing_is_published_unless_the_set_is_exact(self):
        self.pack("@x/types")
        self.reply(["view", 1, ""])
        for tag, names, message in (
            ("v1.5.0", ["@x/types", "@x/client"], "@x/client"),
            ("v1.5.0", ["@x/client"], "@x/types"),
            ("v1.5.1", ["@x/types"], "1.5.1"),
        ):
            with self.subTest(tag=tag, names=names):
                self.assert_refused(message, "npm", tag, self.dist, *names)
        self.assertEqual(self.calls("publish"), [])

    def test_a_relative_folder_is_not_taken_for_a_github_repository(self):
        """npm reads dist/x.tgz as the repository x.tgz of the user dist."""
        file = self.pack("@x/types")
        self.reply(["view", 1, ""])
        with contextlib.chdir(self.root):
            self.assertEqual(self.run_step("npm", "v1.5.0", "dist", "@x/types")[0], 0)
            self.assertEqual(self.calls("publish")[0][2], str(Path("dist", file.name).absolute()))

    def test_a_failed_publish_fails_the_step(self):
        self.pack("@x/types")
        self.reply(["view", 1, ""], ["publish", 1, "denied"])
        self.assert_refused("npm publish", "npm", "v1.5.0", self.dist, "@x/types")

    def test_the_action_runs_the_step(self):
        self.pack("@x/types")
        self.pack("@x/client")
        self.reply(["view", 1, ""])
        packages = "@x/types\n@x/client\n"
        self.run_action("publish-npm", TAG="v1.5.0", DIRECTORY=str(self.dist), PACKAGES=packages)
        self.assertEqual(len(self.calls("publish")), 2)


class GithubTests(StepTests):
    def setUp(self):
        super().setUp()
        self.wheel, self.sums = self.root / "x.whl", self.root / "SHA256SUMS"
        self.wheel.write_text("wheel")
        self.sums.write_text("sums")
        self.reply(["view", 1, "release not found"])

    def digest(self, file):
        return "sha256:" + hashlib.sha256(file.read_bytes()).hexdigest()

    def existing(self, *assets, draft=False):
        self.reply(["view", 0, json.dumps({"isDraft": draft, "assets": assets})])

    def test_a_release_gets_its_title_notes_and_files(self):
        status, _ = self.run_step(
            "github", "compiler-v1.5.0", "xian-compiler", self.wheel, self.sums
        )
        self.assertEqual(status, 0)
        self.assertEqual(
            self.calls("create"),
            [
                ["gh", "release", "create", "compiler-v1.5.0", str(self.wheel), str(self.sums)]
                + ["--repo", "xian-technology/xian-py", "--verify-tag"]
                + ["--title", "xian-compiler 1.5.0", "--notes", "- A change.", "--generate-notes"]
            ],
        )

    def test_a_prerelease_is_marked(self):
        self.assertEqual(self.run_step("github", "v1.5.0-rc.1", "xian")[0], 0)
        self.assertEqual(self.calls("create")[0][-1], "--prerelease")

    def test_a_pattern_stands_for_its_files_and_may_not_be_empty(self):
        self.assertEqual(self.run_step("github", "v1.5.0", "xian", self.root / "x.*")[0], 0)
        self.assertIn(str(self.wheel), self.calls("create")[0])
        self.assert_refused("*.apk", "github", "v1.5.0", "xian", self.wheel, self.root / "*.apk")
        self.assertEqual(len(self.calls("create")), 1)

    def test_ambiguous_asset_names_are_refused_before_creating_a_release(self):
        other = self.root / "other"
        other.mkdir()
        (other / self.wheel.name).write_text("different")
        self.assert_refused(
            "duplicate", "github", "v1.5.0", "xian", self.wheel, other / "*.whl"
        )
        self.assert_refused("not a file", "github", "v1.5.0", "xian", other)
        self.assertEqual(self.calls(), [])

    def test_a_failed_create_fails_the_step(self):
        self.reply(["view", 1, ""], ["create", 1, "no"])
        self.assert_refused("gh release create", "github", "v1.5.0", "xian")

    def test_a_second_run_only_adds_what_is_missing(self):
        self.existing({"name": "x.whl", "digest": self.digest(self.wheel)})
        self.assertEqual(self.run_step("github", "v1.5.0", "xian", self.wheel, self.sums)[0], 0)
        self.assertEqual(self.calls("create"), [])
        self.assertEqual(
            self.calls("upload"),
            [
                [
                    "gh",
                    "release",
                    "upload",
                    "v1.5.0",
                    str(self.sums),
                    "--repo",
                    "xian-technology/xian-py",
                ]
            ],
        )
        self.assertEqual(self.calls("edit"), [])

    def test_a_complete_release_stays_untouched(self):
        self.existing({"name": "x.whl", "digest": self.digest(self.wheel)})
        self.assertEqual(self.run_step("github", "v1.5.0", "xian", self.wheel)[0], 0)
        self.assertEqual([call[2] for call in self.calls("gh")], ["view"])

    def test_a_draft_left_by_a_broken_run_is_completed(self):
        self.existing(draft=True)
        self.assertEqual(self.run_step("github", "v1.5.0", "xian", self.wheel)[0], 0)
        self.assertEqual([call[2] for call in self.calls("gh")], ["view", "upload", "edit"])
        self.assertIn("--draft=false", self.calls("edit")[0])

    def test_a_published_file_is_never_replaced(self):
        self.existing({"name": "x.whl", "digest": "sha256:other"})
        self.assert_refused("x.whl differs", "github", "v1.5.0", "xian", self.sums, self.wheel)
        self.assertEqual(self.calls("upload"), [])

    def test_the_action_runs_the_step(self):
        inputs = {"TAG": "v1.5.0", "NAME": "xian", "FILES": f"{self.wheel}\n{self.root}/SHA*\n"}
        self.run_action("github-release", **inputs)
        self.assertEqual(self.calls("create")[0][4:6], [str(self.wheel), str(self.sums)])
        self.run_action("github-release", TAG="v1.5.0", NAME="xian", FILES="")
        self.assertEqual(self.calls("create")[1][4], "--repo")


if __name__ == "__main__":
    unittest.main()
