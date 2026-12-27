import contextlib
import importlib.util
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).absolute().parents[1]
SPEC = importlib.util.spec_from_file_location("smoke_pins", ROOT / "scripts/check_smoke_pins.py")
smoke_pins = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(smoke_pins)


class SmokePinTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name) / "xian-js"
        self.git("init", "-q", str(self.repo), at=self.repo.parent)

    def git(self, *arguments, at=None):
        subprocess.run(
            ["git", "-C", str(at or self.repo), "-c", "user.name=x", "-c", "user.email=x@x", *arguments],
            check=True,
        )

    def commit(self, *tags):
        self.git("commit", "-q", "--allow-empty", "-m", "x")
        for tag in tags:
            self.git("tag", tag)

    def run_command(self):
        printed = io.StringIO()
        with (
            patch("sys.argv", ["check_smoke_pins.py", str(self.repo)]),
            contextlib.redirect_stdout(printed),
        ):
            return smoke_pins.main(), printed.getvalue().strip()

    def test_a_checkout_that_holds_the_last_release_passes(self):
        self.commit("v0.9.0")
        self.commit("v0.10.0")
        self.assertEqual(self.run_command(), (0, "xian-js holds its last release, v0.10.0"))
        self.commit()
        self.assertEqual(self.run_command()[0], 0)

    def test_a_checkout_from_before_the_last_release_is_an_error(self):
        self.commit("v0.9.0")
        self.commit("v0.10.0")
        self.git("checkout", "-q", "v0.9.0")
        code, printed = self.run_command()
        self.assertEqual(code, 1)
        self.assertIn("xian-js: the pinned commit is older than v0.10.0", printed)

    def test_a_prerelease_does_not_ask_for_a_new_pin(self):
        self.commit("v0.9.0")
        self.commit("v0.10.0-beta.1")
        self.git("checkout", "-q", "v0.9.0")
        self.assertEqual(self.run_command()[0], 0)

    def test_a_checkout_without_tags_is_an_error(self):
        self.commit()
        code, printed = self.run_command()
        self.assertEqual(code, 1)
        self.assertIn("xian-js: no release tag", printed)


if __name__ == "__main__":
    unittest.main()
