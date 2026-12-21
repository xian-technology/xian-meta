import importlib.util
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "constant_parity",
    Path(__file__).absolute().parents[1] / "scripts/check_consensus_constant_parity.py",
)
parity = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(parity)

GROUPS = {
    "voting power cap": (
        ("contract.py", r"^MAX_POWER = (.+)$"),
        ("node.rs", r"^const MAX_POWER: u64 = (.+);$"),
    ),
    "revision": (
        ("app.py", r'^REVISION = "([^"]+)"$'),
        ("docs.md", r"\| `revision` \| `([^`]+)` \|"),
    ),
}


def workspace(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / name).write_text(text)
    return root


MATCHING = {
    "contract.py": "MAX_POWER = 1152921504606846975\n",
    "node.rs": "const MAX_POWER: u64 = i64::MAX as u64 / 8;\n",
    "app.py": 'REVISION = "rev-3"\n',
    "docs.md": "| `revision` | `rev-3` |\n",
}


class ConsensusConstantParityTests(unittest.TestCase):
    def check(self, files):
        with tempfile.TemporaryDirectory() as directory:
            return parity.check(workspace(Path(directory), files), GROUPS)

    def test_equal_values_in_different_spellings_pass(self):
        self.assertEqual(self.check(MATCHING), [])

    def test_language_spellings_evaluate_to_the_same_integer(self):
        for text in (
            "(2**63 - 1) // 8",
            "i64::MAX as u64 / 8",
            "i64::MAX / 8",
            "1_152_921_504_606_846_975",
            "1,152,921,504,606,846,975",
        ):
            self.assertEqual(parity.value(text), 2**60 - 1, text)
        self.assertEqual(parity.value("8 * 1024 * 1024"), 8 * 2**20)
        self.assertEqual(parity.value("10 ** 61 - 1"), 10**61 - 1)
        self.assertEqual(parity.value("2 ** 512"), 2**512)
        self.assertEqual(parity.value("rev-3"), "rev-3")

    def test_unsupported_expressions_are_not_evaluated(self):
        for text in ("__import__('os')", "MAX + 1", "2 ** 100000"):
            with self.assertRaises(ValueError, msg=text):
                parity.value(text)

    def test_a_drifted_site_names_every_value(self):
        errors = self.check(MATCHING | {"node.rs": "const MAX_POWER: u64 = i64::MAX as u64 / 4;\n"})
        self.assertEqual(len(errors), 1)
        self.assertIn("voting power cap", errors[0])
        self.assertIn("contract.py=1152921504606846975", errors[0])
        self.assertIn("node.rs=2305843009213693951", errors[0])

    def test_missing_files_and_definitions_are_errors(self):
        missing_file = dict(MATCHING)
        del missing_file["docs.md"]
        self.assertEqual(self.check(missing_file), ["revision: docs.md is missing"])
        moved = self.check(MATCHING | {"app.py": 'NEW_REVISION = "rev-3"\n'})
        self.assertEqual(len(moved), 1)
        self.assertIn("app.py no longer matches", moved[0])

    def test_a_definition_must_be_unique(self):
        errors = self.check(MATCHING | {"app.py": 'REVISION = "rev-3"\nREVISION = "rev-4"\n'})
        self.assertEqual(len(errors), 1)
        self.assertIn("app.py matches 2 times", errors[0])

    def test_main_fails_and_lists_every_unreadable_site(self):
        with tempfile.TemporaryDirectory() as directory:
            argv = ["check", "--workspace-root", directory]
            with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()) as output:
                self.assertEqual(parity.main(), 1)
        sites = sum(len(sites) for sites in parity.GROUPS.values())
        self.assertEqual(output.getvalue().count(" is missing"), sites)
        self.assertNotIn("agree", output.getvalue())

    def test_the_real_definitions_cover_every_language(self):
        suffixes = {
            Path(path).suffix for sites in parity.GROUPS.values() for path, _pattern in sites
        }
        self.assertTrue({".py", ".rs", ".md"} <= suffixes)
        self.assertTrue(all(len(sites) >= 2 for sites in parity.GROUPS.values()))


if __name__ == "__main__":
    unittest.main()
