import contextlib
import importlib.util
import io
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).absolute().parents[1]
SPEC = importlib.util.spec_from_file_location("protect_tags", ROOT / "scripts/protect_tags.py")
protect_tags = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(protect_tags)

CATALOG = {"core": [{"repo": "node"}, {"repo": "node"}], "apps": [{"repo": "app"}]}


class GitHub:
    """Keeps rulesets the way GitHub does, with its own extra fields."""

    def __init__(self):
        self.rulesets = {"node": {}, "app": {}}
        self.closed = set()
        self.writes = []

    def __call__(self, method, path, body=None):
        _, _, repo, _, *number = path.split("/")
        found = self.rulesets[repo]
        if method == "GET" and number:
            return found[int(number[0])]
        if method == "GET":
            keys = ("id", "name", "target")
            return [{key: ruleset[key] for key in keys} for ruleset in found.values()]
        if repo in self.closed:
            raise protect_tags.GitHubError(f"{path}: Upgrade to GitHub Pro")
        self.writes.append((method, repo))
        key = int(number[0]) if number else len(found) + 1
        rules = [{**rule, "parameters": {}} for rule in body["rules"]]
        found[key] = {**body, "id": key, "rules": rules[::-1], "node_id": "x"}
        return found[key]


class ProtectTagsTests(unittest.TestCase):
    def setUp(self):
        self.github = GitHub()

    def run_command(self, command):
        printed = io.StringIO()
        with (
            patch("sys.argv", ["protect_tags.py", command]),
            patch.object(protect_tags, "api", self.github),
            patch.object(protect_tags, "read_catalog", lambda: CATALOG),
            contextlib.redirect_stdout(printed),
        ):
            return protect_tags.main(), printed.getvalue()

    def test_check_names_open_repositories_and_changes_nothing(self):
        status, printed = self.run_command("check")
        self.assertEqual(status, 1)
        self.assertEqual(printed, "node: tags are not protected\napp: tags are not protected\n")
        self.assertEqual(self.github.writes, [])

    def test_apply_blocks_changes_of_every_tag_for_everybody(self):
        self.assertEqual(self.run_command("apply")[0], 0)
        self.assertEqual(self.github.writes, [("POST", "node"), ("POST", "app")])
        ruleset = self.github.rulesets["node"][1]
        self.assertEqual(ruleset["target"], "tag")
        self.assertEqual(ruleset["enforcement"], "active")
        self.assertEqual(ruleset["bypass_actors"], [])
        self.assertEqual(ruleset["conditions"]["ref_name"], {"include": ["~ALL"], "exclude": []})
        # Creating a tag stays possible.
        self.assertEqual({rule["type"] for rule in ruleset["rules"]}, {"update", "deletion"})
        self.assertEqual(self.run_command("check"), (0, "All release tags are protected\n"))

    def test_applying_twice_changes_nothing(self):
        self.run_command("apply")
        self.github.writes.clear()
        self.assertEqual(self.run_command("apply")[0], 0)
        self.assertEqual(self.github.writes, [])

    def test_a_weakened_ruleset_is_found_and_repaired(self):
        for change in (
            {"enforcement": "disabled"},
            {"bypass_actors": [{"actor_id": 5}]},
            {"rules": [{"type": "deletion"}]},
            {"conditions": {"ref_name": {"include": ["refs/tags/v0*"], "exclude": []}}},
        ):
            with self.subTest(change=change):
                self.run_command("apply")
                self.github.rulesets["node"][1].update(change)
                self.github.writes.clear()
                status, printed = self.run_command("check")
                self.assertEqual((status, printed), (1, "node: tags are not protected\n"))
                self.assertEqual(self.run_command("apply")[0], 0)
                self.assertEqual(self.github.writes, [("PUT", "node")])
                self.assertEqual(self.run_command("check")[0], 0)

    def test_other_rulesets_are_left_alone(self):
        other = {"id": 7, "name": "Release tags", "target": "branch"}
        self.github.rulesets["node"][7] = dict(other)
        self.run_command("apply")
        self.assertEqual(self.github.rulesets["node"][7], other)
        self.assertEqual(self.github.writes[0], ("POST", "node"))

    def test_a_refusing_repository_does_not_stop_the_others(self):
        self.github.closed.add("node")
        status, printed = self.run_command("apply")
        self.assertEqual(status, 1)
        self.assertIn("node: ", printed)
        self.assertIn("Upgrade", printed)
        self.assertEqual(self.github.writes, [("POST", "app")])


class ApiTests(unittest.TestCase):
    def test_a_refused_call_carries_the_answer_of_github(self):
        with patch.object(protect_tags, "GH", ("bash", "-c", 'echo \'{"message": "no"}\'; exit 1')):
            with self.assertRaisesRegex(protect_tags.GitHubError, "no"):
                protect_tags.api("GET", "repos/x/y/rulesets")

    def test_the_body_goes_in_and_the_answer_comes_back(self):
        with patch.object(protect_tags, "GH", ("bash", "-c", "cat")):
            self.assertEqual(protect_tags.api("POST", "x", {"a": 1}), {"a": 1})


if __name__ == "__main__":
    unittest.main()
