"""Unit tests for scripts/ci_scope.py fail-closed PR CI scope classification."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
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
        (root / "results" / "demo-skill").mkdir(parents=True)
        (root / "results" / "demo-skill" / "p90-cert.json").write_text("{}", encoding="utf-8")
        (root / "docs").mkdir(parents=True)
        (root / "docs" / "SCOREBOARD.md").write_text("", encoding="utf-8")
        (root / "site").mkdir(parents=True)
        (root / "site" / "catalog.json").write_text("{}", encoding="utf-8")
        (root / "README.md").write_text("", encoding="utf-8")
        (root / "tests" / "skills").mkdir(parents=True)
        (root / "tests" / "skills" / "test_demo_skill_check.py").write_text("", encoding="utf-8")
        (root / "tests" / "skills" / "test_demo_skill_unit.py").write_text("", encoding="utf-8")
        (root / "tests" / "test_live_status.py").write_text("", encoding="utf-8")
        return root

    def test_skill_only_pr_narrows_to_changed_skills_and_all_matching_tests(self) -> None:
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
                [
                    "tests/skills/test_demo_skill_check.py",
                    "tests/skills/test_demo_skill_unit.py",
                    "tests/test_live_status.py",
                ],
            )

    def test_framework_workflow_or_injection_path_fails_closed_without_echoing_path(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = self._make_repo(td)
            for path in (
                "src/p90/runner.py",
                ".github/workflows/ci.yml",
                "scripts/ci_scope.py",
                "tests/test_cli.py",
                "a\nscope=skills",
                "README.md ",
                " skills/demo-skill/manifest.json",
            ):
                res = CI_SCOPE.classify_paths(["skills/demo-skill/manifest.json", path], root)
                self.assertEqual(res["scope"], "full", msg=f"expected full for {path!r}")
                self.assertNotIn("\n", str(res["reason"]))
                self.assertNotIn("scope=skills", str(res["reason"]))

    def test_deletions_missing_manifest_or_missing_tests_fail_closed_to_full(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = self._make_repo(td)
            self.assertEqual(CI_SCOPE.classify_paths([], root)["scope"], "full")
            # Deleting another skill or adding a manifest-less skill dir alongside a valid skill must fail closed
            self.assertEqual(
                CI_SCOPE.classify_paths(
                    ["skills/demo-skill/manifest.json", "skills/deleted-skill/manifest.json"], root
                )["scope"],
                "full",
            )
            self.assertEqual(
                CI_SCOPE.classify_paths(
                    ["skills/demo-skill/manifest.json", "tests/skills/test_deleted_check.py"], root
                )["scope"],
                "full",
            )
            # Removing all matching tests must fail closed to full (never emit scope=skills with empty tests)
            (root / "tests" / "skills" / "test_demo_skill_check.py").unlink()
            (root / "tests" / "skills" / "test_demo_skill_unit.py").unlink()
            (root / "tests" / "test_live_status.py").unlink()
            self.assertEqual(
                CI_SCOPE.classify_paths(["skills/demo-skill/manifest.json"], root)["scope"],
                "full",
            )

    def test_cli_main_writes_single_line_github_output_on_push(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = self._make_repo(td)
            out_file = root / "gh_out.txt"
            rc = CI_SCOPE.main(["--event", "push", "--base-ref", "", "--repo-root", str(root), "--github-output", str(out_file)])
            self.assertEqual(rc, 0)
            lines = out_file.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 4)
            self.assertEqual(lines[0], "scope=full")


if __name__ == "__main__":
    unittest.main()
