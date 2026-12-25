import contextlib
import importlib.util
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).absolute().parents[1]
SPEC = importlib.util.spec_from_file_location("action_pins", ROOT / "scripts/action_pins.py")
action_pins = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(action_pins)

OLD, NEW, OWN = "a" * 40, "b" * 40, "c" * 40
PINS = {
    "actions/checkout": {"track": "v7", "sha": NEW},
    "xian-technology/xian-meta": {"track": "main", "sha": OWN},
}


class RewriteTests(unittest.TestCase):
    def rewrite(self, text):
        return action_pins.rewrite(text, PINS)

    def test_every_form_becomes_the_pinned_commit(self):
        pinned = f"      - uses: actions/checkout@{NEW} # v7\n"
        for reference in ("v7", "v4", "main", OLD, f"{OLD} # v7.0.1", f"{NEW} # v7", f"{NEW}"):
            with self.subTest(reference=reference):
                text = f"      - uses: actions/checkout@{reference}\n"
                self.assertEqual(self.rewrite(text), (pinned, []))

    def test_a_space_at_the_end_of_the_line_hides_nothing(self):
        text = "- uses: actions/checkout@v7 \n- uses: other/tool@v1\t\n"
        expected = f"- uses: actions/checkout@{NEW} # v7\n- uses: other/tool@v1\t\n"
        self.assertEqual(self.rewrite(text), (expected, ["other/tool"]))

    def test_the_text_around_a_reference_is_kept(self):
        text = (
            '  a:\n    - name: x\n      uses: "actions/checkout@v7"\n      with:\n        ref: v7\n'
        )
        expected = text.replace('"actions/checkout@v7"', f"actions/checkout@{NEW} # v7")
        self.assertEqual(self.rewrite(text), (expected, []))

    def test_actions_in_a_folder_follow_their_repository(self):
        text = "  uses: xian-technology/xian-meta/.github/actions/check-dist@main\n"
        expected = f"  uses: xian-technology/xian-meta/.github/actions/check-dist@{OWN} # main\n"
        self.assertEqual(self.rewrite(text), (expected, []))

    def test_local_actions_and_other_text_are_left_alone(self):
        text = "uses: ./.github/actions/x\n# uses: actions/checkout\nrun: echo uses\n"
        self.assertEqual(self.rewrite(text), (text, []))

    def test_an_unlisted_action_is_reported(self):
        text = "- uses: other/tool/sub@v1\n- uses: docker://alpine:3\n- uses: actions/checkout@v7\n"
        rewritten, unknown = self.rewrite(text)
        self.assertEqual(unknown, ["other/tool", "docker://alpine:3"])
        self.assertTrue(
            rewritten.startswith("- uses: other/tool/sub@v1\n- uses: docker://alpine:3\n")
        )


class CommandTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.pins = self.root / "action-pins.json"
        self.pins.write_text(json.dumps(PINS))
        self.write("xian-py/.github/workflows/release.yml", "- uses: actions/checkout@v7\n")
        self.write(
            "xian-abci/.github/actions/x/action.yaml", f"- uses: actions/checkout@{NEW} # v7\n"
        )
        self.write("xian-intentkit/.github/workflows/xian.yml", "- uses: actions/checkout@v4\n")
        self.write("xian-py/docs/x.yml", "- uses: actions/checkout@v4\n")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def run_command(self, *arguments):
        printed = io.StringIO()
        with (
            patch("sys.argv", ["x", *arguments, "--workspace-root", str(self.root)]),
            patch.object(action_pins, "PINS", self.pins),
            contextlib.redirect_stdout(printed),
        ):
            return action_pins.main(), printed.getvalue()

    def test_a_call_without_a_command_is_refused(self):
        with (
            patch("sys.argv", ["x"]),
            self.assertRaises(SystemExit),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            action_pins.main()

    def test_check_names_the_file_and_changes_nothing(self):
        status, printed = self.run_command("check")
        self.assertEqual(status, 1)
        self.assertEqual(printed.count("not pinned"), 1)
        self.assertIn("xian-py/.github/workflows/release.yml", printed)
        text = (self.root / "xian-py/.github/workflows/release.yml").read_text()
        self.assertIn("@v7", text)

    def test_sync_pins_every_repository_except_an_exempt_one(self):
        self.assertEqual(self.run_command("sync")[0], 0)
        self.assertEqual(self.run_command("check"), (0, "Every action is pinned\n"))
        text = (self.root / "xian-intentkit/.github/workflows/xian.yml").read_text()
        self.assertIn("@v4", text)
        self.assertIn("@v4", (self.root / "xian-py/docs/x.yml").read_text())

    def test_sync_reports_an_action_it_does_not_know(self):
        self.write("xian-py/.github/workflows/x.yml", "- uses: other/tool@v1\n")
        for command in ("sync", "check"):
            status, printed = self.run_command(command)
            self.assertEqual(status, 1)
            self.assertIn("x.yml: other/tool is not in action-pins.json", printed)

    def remote(self, name, *commands):
        repository = self.root / name
        repository.mkdir(parents=True)
        git = ["git", "-C", repository, "-c", "user.name=x", "-c", "user.email=x@example.com"]
        for command in (["init", "-q", "-b", "main"], *commands):
            subprocess.run([*git, *command], check=True)
        head = subprocess.run(
            [*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True
        )
        return head.stdout.strip()

    def update(self, *names):
        with patch.object(action_pins, "GITHUB", f"{self.root}/remote/"):
            result = self.run_command("update", *names)
        return result, json.loads(self.pins.read_text())

    def test_update_moves_the_pins_to_the_commit_behind_a_tag(self):
        commit = ["commit", "-q", "--allow-empty", "-m", "x"]
        head = self.remote("remote/actions/checkout", commit, ["tag", "-a", "v7", "-m", "x"])
        (status, printed), pins = self.update()
        self.assertEqual(status, 0)
        self.assertEqual(printed, f"actions/checkout {NEW[:8]} -> {head[:8]}\n")
        self.assertEqual(pins["actions/checkout"], {"track": "v7", "sha": head})
        # Our own actions move only when they are named.
        self.assertEqual(pins["xian-technology/xian-meta"], PINS["xian-technology/xian-meta"])

    def test_update_follows_a_branch_and_can_be_limited(self):
        commit = ["commit", "-q", "--allow-empty", "-m", "x"]
        head = self.remote("remote/xian-technology/xian-meta", commit)
        (status, _), pins = self.update("xian-technology/xian-meta")
        self.assertEqual(status, 0)
        self.assertEqual(pins["xian-technology/xian-meta"], {"track": "main", "sha": head})
        self.assertEqual(pins["actions/checkout"], PINS["actions/checkout"])

    def test_update_refuses_a_missing_track(self):
        self.remote("remote/actions/checkout", ["commit", "-q", "--allow-empty", "-m", "x"])
        (status, printed), pins = self.update("actions/checkout")
        self.assertEqual(status, 1)
        self.assertIn("actions/checkout has no v7", printed)
        self.assertEqual(pins, PINS)


class TableTests(unittest.TestCase):
    def test_the_table_holds_full_commits(self):
        pins = json.loads((ROOT / "action-pins.json").read_text())
        self.assertEqual(list(pins), sorted(pins, key=str.lower))
        for name, pin in pins.items():
            self.assertEqual(set(pin), {"track", "sha"}, name)
            self.assertRegex(pin["sha"], r"^[0-9a-f]{40}$", name)


if __name__ == "__main__":
    unittest.main()
