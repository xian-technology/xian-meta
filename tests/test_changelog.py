import contextlib
import importlib.util
import io
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).absolute().parents[1]
SPEC = importlib.util.spec_from_file_location("changelog", ROOT / "scripts/changelog.py")
changelog = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(changelog)

EMPTY = "# Changelog\n\n## Unreleased\n"
RELEASED = """
## 1.4.0 - 2026-12-22

### Fixed

- Refuse a negative amount.

## 1.3.0 - 2026-12-01

### Added

- Names.
"""


def text(*groups, released=RELEASED):
    entries = "".join(f"\n### {group}\n\n- {group} entry.\n" for group in groups)
    return EMPTY + entries + released


class ChangelogTests(unittest.TestCase):
    def test_the_headings_decide_the_next_version(self):
        for groups, latest, level in (
            (["Fixed"], "1.4.0", "patch"),
            (["Added"], "1.4.0", "minor"),
            (["Changed", "Fixed"], "1.4.0", "minor"),
            (["Breaking", "Added"], "1.4.0", "major"),
            (["Breaking"], "0.13.0", "minor"),
            (["Fixed"], "0.13.0", "patch"),
            ([], "1.4.0", None),
        ):
            with self.subTest(groups=groups, latest=latest):
                self.assertEqual(changelog.level(text(*groups), latest), level)

    def test_a_release_moves_the_unreleased_entries_under_its_version(self):
        rolled = changelog.release(text("Added"), "1.5.0", "2026-12-26")
        expected = EMPTY + "\n## 1.5.0 - 2026-12-26\n\n### Added\n\n- Added entry.\n" + RELEASED
        self.assertEqual(rolled, expected)
        self.assertIsNone(changelog.level(rolled, "1.5.0"))
        self.assertEqual(changelog.newest(rolled), "1.5.0")

    def test_preparing_the_same_release_again_changes_nothing(self):
        rolled = changelog.release(text("Added"), "1.5.0", "2026-12-26")
        self.assertEqual(changelog.release(rolled, "1.5.0", "2026-12-27"), rolled)

    def test_an_entry_added_after_the_preparation_is_not_lost(self):
        with self.assertRaisesRegex(changelog.ChangelogError, "1.4.0 is prepared"):
            changelog.release(text("Fixed"), "1.4.0", "2026-12-26")

    def test_a_release_without_entries_is_refused(self):
        with self.assertRaisesRegex(changelog.ChangelogError, "nothing under Unreleased"):
            changelog.release(text(), "1.5.0", "2026-12-26")

    def test_the_first_release_needs_no_earlier_section(self):
        first = text("Added", released="")
        self.assertIsNone(changelog.newest(first))
        self.assertIn("## 0.1.0 - 2026-12-26", changelog.release(first, "0.1.0", "2026-12-26"))

    def test_notes_are_the_section_of_the_version(self):
        self.assertEqual(
            changelog.notes(text("Added"), "1.4.0"), "### Fixed\n\n- Refuse a negative amount.\n"
        )
        with self.assertRaisesRegex(changelog.ChangelogError, "no section for 1.5.0"):
            changelog.notes(text("Added"), "1.5.0")

    def test_a_prerelease_shows_what_is_unreleased(self):
        self.assertEqual(
            changelog.notes(text("Added"), "1.5.0-beta.1"), "### Added\n\n- Added entry.\n"
        )

    def test_a_malformed_changelog_is_refused(self):
        for broken, message in (
            ("# Changelog\n" + RELEASED, "Unreleased"),
            (text("Improved"), "Improved"),
            (EMPTY + "\n- No heading.\n" + RELEASED, "below a heading"),
            (EMPTY + "\n### Fixed\n" + RELEASED, "Fixed has no entry"),
            (text("Fixed") + "\n## 1.4.0 - 2026-12-02\n\n### Fixed\n\n- Twice.\n", "twice"),
            (text("Fixed") + "\n## Next\n\n### Fixed\n\n- X.\n", "Next"),
        ):
            with self.subTest(message=message):
                with self.assertRaisesRegex(changelog.ChangelogError, message):
                    changelog.sections(broken)

    def test_each_package_keeps_its_changelog_in_its_own_folder(self):
        self.assertEqual(changelog.location([]), "CHANGELOG.md")
        self.assertEqual(changelog.location(["client/", "other/"]), "client/CHANGELOG.md")


class CommandTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.file = Path(directory.name) / "CHANGELOG.md"
        self.output = Path(directory.name) / "output"

    def run_command(self, *arguments):
        printed = io.StringIO()
        environment = {**os.environ, "GITHUB_OUTPUT": str(self.output)}
        with (
            patch("sys.argv", ["changelog.py", *arguments, "--file", str(self.file)]),
            patch.dict(os.environ, environment),
            contextlib.redirect_stdout(printed),
        ):
            return changelog.main(), printed.getvalue()

    def test_release_rolls_the_file(self):
        self.file.write_text(text("Changed"))
        self.assertEqual(self.run_command("release", "1.5.0")[0], 0)
        self.assertEqual(changelog.newest(self.file.read_text()), "1.5.0")

    def test_notes_are_handed_to_the_workflow_for_any_tag_form(self):
        self.file.write_text(text())
        for tag in ("v1.4.0", "compiler-core-v1.4.0", "1.4.0"):
            self.output.write_text("earlier=1\n")
            self.assertEqual(self.run_command("notes", tag)[0], 0)
            earlier, first, *lines, last = self.output.read_text().splitlines()
            self.assertEqual(earlier, "earlier=1")
            self.assertEqual(first, f"notes<<{last}")
            self.assertEqual("\n".join(lines), "### Fixed\n\n- Refuse a negative amount.")

    def test_a_missing_section_fails_the_workflow(self):
        self.file.write_text(text())
        status, printed = self.run_command("notes", "v9.9.9")
        self.assertEqual(status, 1)
        self.assertIn("::error::", printed)
        self.assertIn("no section for 9.9.9", printed)

    def test_the_shared_action_runs_the_command(self):
        action = ROOT / ".github/actions/release-notes"
        script = (action / "action.yml").read_text().split("      run: ")[1]
        self.file.write_text(text())
        environment = {
            **os.environ,
            "GITHUB_ACTION_PATH": str(action),
            "GITHUB_OUTPUT": str(self.output),
            "TAG": "client-v1.3.0",
            "FILE": str(self.file),
        }
        subprocess.run(["bash", "-c", script], env=environment, check=True)
        self.assertIn("### Added\n\n- Names.\n", self.output.read_text())

    def test_a_tag_from_before_the_changelog_has_empty_notes(self):
        self.assertEqual(self.run_command("notes", "v0.1.0")[0], 0)
        self.assertRegex(self.output.read_text(), r"^notes<<(\S+)\n\1\n$")


if __name__ == "__main__":
    unittest.main()
