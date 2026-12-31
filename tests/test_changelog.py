import contextlib
import importlib.util
import io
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

    def test_a_mention_in_the_preamble_is_not_the_release_heading(self):
        preamble = "# Changelog\n\nPut new entries under ## Unreleased\n"
        source = text("Fixed").replace("# Changelog\n", preamble)
        rolled = changelog.release(source, "1.4.1", "2026-12-26")
        self.assertTrue(rolled.startswith(preamble))
        self.assertEqual(changelog.notes(rolled, "1.4.1"), "### Fixed\n\n- Fixed entry.\n")

    def test_a_version_on_the_last_line_prevents_a_duplicate_release(self):
        source = text("Added", released="\n## 1.5.0 - 2026-12-26")
        with self.assertRaisesRegex(changelog.ChangelogError, "1.5.0 is prepared"):
            changelog.release(source, "1.5.0", "2026-12-27")

    def test_an_empty_unreleased_heading_needs_no_trailing_newline(self):
        self.assertEqual(changelog.sections(EMPTY.rstrip()), {"Unreleased": ""})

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

    def run_command(self, *arguments):
        printed = io.StringIO()
        with (
            patch("sys.argv", ["changelog.py", *arguments, "--file", str(self.file)]),
            contextlib.redirect_stdout(printed),
        ):
            return changelog.main(), printed.getvalue()

    def test_missing_command_prints_usage(self):
        message = io.StringIO()
        with (
            patch("sys.argv", ["changelog.py"]),
            contextlib.redirect_stderr(message),
            self.assertRaises(SystemExit) as result,
        ):
            changelog.main()
        self.assertEqual(result.exception.code, 2)
        self.assertIn("usage:", message.getvalue())

    def test_release_rolls_the_file(self):
        self.file.write_text(text("Changed"))
        self.assertEqual(self.run_command("release", "1.5.0")[0], 0)
        self.assertEqual(changelog.newest(self.file.read_text()), "1.5.0")

    def test_invalid_version_cannot_make_the_file_unreadable(self):
        for version in ("v1.5.0", "1.5", "1.5.0-beta.1"):
            with self.subTest(version=version):
                self.file.write_text(text("Fixed"))
                status, printed = self.run_command("release", version)
                self.assertEqual(status, 1)
                self.assertIn("expected a title", printed)
                self.assertEqual(self.file.read_text(), text("Fixed"))

    def test_a_refused_release_leaves_the_file_alone(self):
        self.file.write_text(text())
        status, printed = self.run_command("release", "1.5.0")
        self.assertEqual(status, 1)
        self.assertIn("nothing under Unreleased", printed)
        self.assertEqual(self.file.read_text(), text())


if __name__ == "__main__":
    unittest.main()
