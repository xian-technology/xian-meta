import importlib.util
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "except_compat", Path(__file__).absolute().parents[1] / "scripts/check_python_except_compat.py"
)
compat = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(compat)

BARE = "try:\n    pass\nexcept KeyError, TypeError:\n    pass\n"


def checked_files(repo: Path) -> list[str]:
    return sorted(str(path.relative_to(repo)) for path in compat.iter_python_files(repo))


class PythonExceptCompatTests(unittest.TestCase):
    def test_unparenthesized_handlers_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "module.py"
            source.write_text(BARE)
            errors = compat.check_file(source, Path(directory))
        self.assertEqual(len(errors), 1)
        self.assertIn("except (KeyError, TypeError):", errors[0])

    def test_tool_scratch_and_build_outputs_are_not_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            for folder in ("src", ".metrics/scan-1/src", "target/coverage", "graphify-out"):
                (repo / folder).mkdir(parents=True)
                (repo / folder / "module.py").write_text(BARE)
            self.assertEqual(checked_files(repo), ["src/module.py"])

    def test_main_reports_sources_and_missing_repos(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "clean").mkdir()
            (root / "clean" / "module.py").write_text("try:\n    pass\nexcept (A, B):\n    pass\n")
            (root / "dirty").mkdir()
            (root / "dirty" / "module.py").write_text(BARE)

            def run(*repos):
                argv = ["check", "--workspace-root", directory]
                for repo in repos:
                    argv += ["--repo", repo]
                with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()), redirect_stderr(
                    io.StringIO()
                ) as errors:
                    return compat.main(), errors.getvalue()

            self.assertEqual(run("clean"), (0, ""))
            status, errors = run("clean", "dirty", "absent")
            self.assertEqual(status, 1)
            self.assertIn("dirty/module.py:3", errors)
            self.assertIn("absent: repo path is missing", errors)


if __name__ == "__main__":
    unittest.main()
