"""Unit tests for scripts/ci_scope.py fail-closed PR CI scope classification."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("ci_scope", ROOT / "scripts" / "ci_scope.py")
assert SPEC is not None and SPEC.loader is not None
CI_SCOPE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CI_SCOPE)


class TestCiScope(unittest.TestCase):
    def _make_repo(self, td: str) -> Path:
        root = Path(td)
        (root / "skills" / "demo-skill").mkdir(parents=True)
        (root / "skills" / "demo-skill" / "manifest.json").write_text("{}", encoding="utf-8")
        (root / "tests" / "skills").mkdir(parents=True)
        (root / "tests" / "skills" / "test_demo_skill_check.py").write_text("", encoding="utf-8")
        (root / "tests" / "test_live_status.py").write_text("", encoding="utf-8")
        return root

    def test_skill_only_pr_narrows_to_changed_skills_and_tests(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = self._make_repo(td)
            res = CI_SCOPE.classify_paths(
                [
                    "skills/demo-skill/manifest.json",
                    "results/demo-skill/p90-cert.json",
                    "docs/SCOREBOARD.md",
                    "site/catalog.json",
                    "README.md",
                ],
                root,
            )
            self.assertEqual(res["scope"], "skills")
            self.assertEqual(res["skills"], ["demo-skill"])
            self.assertEqual(
                res["tests"],
                ["tests/skills/test_demo_skill_check.py", "tests/test_live_status.py"],
            )

    def test_framework_or_workflow_change_fails_closed_to_full(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = self._make_repo(td)
            for path in ("src/p90/runner.py", ".github/workflows/ci.yml", "scripts/ci_scope.py", "tests/test_cli.py"):
                res = CI_SCOPE.classify_paths(["skills/demo-skill/manifest.json", path], root)
                self.assertEqual(res["scope"], "full", msg=f"expected full for {path}")

    def test_empty_diff_or_deleted_only_skill_fails_closed_to_full(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = self._make_repo(td)
            self.assertEqual(CI_SCOPE.classify_paths([], root)["scope"], "full")
            self.assertEqual(CI_SCOPE.classify_paths(["skills/deleted-skill/manifest.json"], root)["scope"], "full")


if __name__ == "__main__":
    unittest.main()
