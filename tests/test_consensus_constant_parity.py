import importlib.util
import io
import re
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
        self.assertEqual(parity.value("0.3.2"), "0.3.2")
        self.assertEqual(parity.value("_accounts.records:"), "_accounts.records:")
        self.assertEqual(parity.value("currency.balances"), "currency.balances")

    def test_sizes_in_the_docs_compare_with_the_bytes_in_the_code(self):
        self.assertEqual(parity.value("128 KiB"), parity.value("128 * 1024"))
        self.assertEqual(parity.value("8 MiB"), parity.value("8 * 1024 * 1024"))

    def test_each_network_compares_its_own_column_with_its_own_bundle(self):
        groups = {k: v for k, v in parity.network_settings().items() if "max_validators" in k}
        files = {
            parity.MAINNET_BUNDLE: '        "max_validators": 13,\n',
            parity.LOCAL_BUNDLE: '        "max_validators": 5,\n',
            parity.NETWORK_PARAMETERS: "| `max_validators` | 13 | 5 |\n",
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path in files:
                (root / path).parent.mkdir(parents=True, exist_ok=True)
            self.assertEqual(parity.check(workspace(root, files), groups), [])
            (root / parity.NETWORK_PARAMETERS).write_text("| `max_validators` | 13 | 6 |\n")
            errors = parity.check(root, groups)
        self.assertEqual(len(errors), 1)
        self.assertIn("local max_validators differs", errors[0])

    def test_unsupported_expressions_are_not_evaluated(self):
        for text in ("__import__('os')", "MAX + 1", "2 ** 100000", '2 ** b"a"', 'b"a" + 1'):
            with self.assertRaises(ValueError, msg=text):
                parity.value(text)

    def test_byte_and_text_literals_compare_by_their_bytes(self):
        tag = parity.value('b"XIAN-AUTH\\0\\x01"')
        self.assertEqual(tag, b"XIAN-AUTH\0\x01")
        self.assertEqual(parity.value('"XIAN-AUTH\\0\\x01"'), tag)
        self.assertEqual(parity.value('b"XIAN-AUTH\\0" + b"\\x01"'), tag)
        self.assertNotEqual(parity.value('b"XIAN-AUTH\\0\\x02"'), tag)
        self.assertEqual(parity.value('"ab12"'), b"ab12")

    def test_names_resolve_to_definitions_in_the_same_file(self):
        groups = {
            "verify cost": (
                ("crypto.rs", r"charge\((BASE \+ [\d_]+) \+ 8 \* len\)"),
                ("docs.md", r"^\| `verify` \| ([\d,]+) \|$"),
            ),
            "tag": (
                ("hybrid.py", r"^FRAME_TAG = (.+)$"),
                ("crypto.rs", r"^const TAG: &\[u8\] = (.+);$"),
            ),
        }
        files = {
            "crypto.rs": (
                "pub(crate) const BASE: u64 = 95_000;\n"
                'const TAG: &[u8] = b"AUTH\\0\\x01";\n'
                "charge(BASE + 550_000 + 8 * len)\n"
            ),
            "docs.md": "| `verify` | 645,000 |\n",
            "hybrid.py": 'DOMAIN = b"AUTH\\0"\nFRAME_TAG = DOMAIN + b"\\x01"\n',
        }
        with tempfile.TemporaryDirectory() as directory:
            root = workspace(Path(directory), files)
            self.assertEqual(parity.check(root, groups), [])
            (root / "docs.md").write_text("| `verify` | 650,000 |\n")
            errors = parity.check(root, groups)
        self.assertEqual(len(errors), 1)
        self.assertIn("crypto.rs=645000", errors[0])

    def test_javascript_constants_resolve_too(self):
        groups = {"record": (("bytes.ts", r"^export const PAY_BYTES = (.+);$"), ("a.py", r"^PAY = (.+)$"))}
        files = {
            "bytes.ts": "export const BODY = 5 + 48;\nexport const PAY_BYTES = BODY + 2 * (1952 + 3309);\n",
            "a.py": "PAY = 10_575\n",
        }
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(parity.check(workspace(Path(directory), files), groups), [])

    def test_names_resolve_through_a_bounded_chain(self):
        groups = {"cost": (("a.rs", r"charge\((.+)\)"), ("b.md", r"cost (\d+)"))}

        def chain(length):
            lines = [f"const N{i}: u64 = N{i + 1};" for i in range(length - 1)]
            return "\n".join([*lines, f"const N{length - 1}: u64 = 7;", "charge(N0)", ""])

        for length, errors in ((parity.MAX_NAME_DEPTH, 0), (parity.MAX_NAME_DEPTH + 1, 1)):
            with tempfile.TemporaryDirectory() as directory:
                root = workspace(Path(directory), {"a.rs": chain(length), "b.md": "cost 7\n"})
                self.assertEqual(len(parity.check(root, groups)), errors, length)

    def test_an_unknown_or_ambiguous_name_is_an_error(self):
        groups = {"cost": (("a.rs", r"charge\((.+)\)"), ("b.md", r"cost (\d+)"))}
        for text in (
            "charge(MISSING + 1)\n",
            "const X: u64 = 1;\nconst X: u64 = 2;\ncharge(X)\n",
            "const X: u64 = Y;\nconst Y: u64 = X;\ncharge(X)\n",
        ):
            with tempfile.TemporaryDirectory() as directory:
                root = workspace(Path(directory), {"a.rs": text, "b.md": "cost 1\n"})
                errors = parity.check(root, groups)
            self.assertEqual(len(errors), 1, text)
            self.assertIn("a.rs", errors[0])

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

    def test_ci_checks_out_every_repo_the_real_definitions_read(self):
        workflow = (Path(__file__).absolute().parents[1] / ".github/workflows/validate.yml").read_text()
        checked_out = set(re.findall(r"^          path: (\S+)$", workflow, re.MULTILINE))
        repos = {path.split("/")[0] for sites in parity.GROUPS.values() for path, _ in sites}
        self.assertEqual(repos - checked_out, set())

    def test_the_real_definitions_cover_every_language(self):
        suffixes = {
            Path(path).suffix for sites in parity.GROUPS.values() for path, _pattern in sites
        }
        self.assertTrue({".py", ".rs", ".md"} <= suffixes)
        self.assertTrue(all(len(sites) >= 2 for sites in parity.GROUPS.values()))

    def test_the_protocol_table_constants_are_checked_against_vm_core(self):
        protocols = "xian-contracting/packages/xian-vm-core/src/protocols.rs"
        for name in (
            "protocol stop exit code",
            "public upgrade lead floor",
            "public upgrade cancel cutoff",
            "local upgrade lead floor",
            "local upgrade cancel cutoff",
            "release protocols",
            "account authorization revision",
        ):
            with self.subTest(name):
                paths = [path for path, _pattern in parity.GROUPS[name]]
                self.assertTrue(
                    protocols in paths or name.startswith("local"), paths
                )
                self.assertTrue(any(path.endswith(".md") for path in paths), paths)

    def test_the_real_workspace_agrees_on_the_protocol_constants(self):
        root = Path(__file__).absolute().parents[2]
        if not (root / "xian-contracting").is_dir():
            self.skipTest("the sibling repos are not checked out")
        groups = {
            name: sites
            for name, sites in parity.GROUPS.items()
            if "protocol" in name or "upgrade" in name or name.endswith("revision")
        }
        self.assertEqual(parity.check(root, groups), [])


if __name__ == "__main__":
    unittest.main()
