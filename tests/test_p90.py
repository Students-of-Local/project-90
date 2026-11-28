"""Unit tests for the p90 schema validator, runner helpers, and scoreboard."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.backends import _parse_params_b, strip_think_tags  # noqa: E402
from p90.cli import build_parser  # noqa: E402
from p90.runner import _strip_frontmatter  # noqa: E402
from p90.schema import discover_skills, validate_repo  # noqa: E402
from p90.scoreboard import render_scoreboard  # noqa: E402


class TestP90Core(unittest.TestCase):
    def test_repo_validates_cleanly(self) -> None:
        errors = validate_repo(ROOT)
        self.assertEqual(errors, [], f"Repo validation failed: {errors}")
        skills = discover_skills(ROOT)
        self.assertIn("conventional-commit", skills)
        self.assertIn("invoice-extract", skills)

    def test_parse_params_b(self) -> None:
        self.assertEqual(_parse_params_b("1.7B"), 1.7)
        self.assertEqual(_parse_params_b("500M"), 0.5)
        self.assertEqual(_parse_params_b(1_700_000_000), 1.7)
        self.assertEqual(_parse_params_b("hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M"), 1.7)
        self.assertIsNone(_parse_params_b("unknown-model"))

    def test_strip_think_tags(self) -> None:
        cleaned, thoughts = strip_think_tags("<think>step 1\nstep 2</think>\nfeat(cli): add flag")
        self.assertEqual(cleaned, "feat(cli): add flag")
        self.assertIn("step 1", thoughts)

    def test_strip_frontmatter_and_cli_parser(self) -> None:
        raw = "---\nname: demo\ndescription: x\n---\n\n# Body\nhello"
        self.assertEqual(_strip_frontmatter(raw), "# Body\nhello")
        parser = build_parser()
        args = parser.parse_args(["verify"])
        self.assertEqual(args.cmd, "verify")

    def test_scoreboard_renders_from_temp_results(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            (troot / "registry").mkdir()
            (troot / "registry" / "tasks.json").write_text(
                json.dumps({"tasks": [{"id": "demo", "domain": "dev-git", "priority": 1, "status": "verified"}]}),
                encoding="utf-8",
            )
            rdir = troot / "results" / "demo"
            rdir.mkdir(parents=True)
            base = {
                "skill_id": "demo",
                "domain": "dev-git",
                "model": {"model": "hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M", "disk_size_gb": 1.1},
                "summary": {
                    "passed": 10,
                    "total": 10,
                    "failures": 0,
                    "pass_rate": 100.0,
                    "zero_failures": True,
                    "avg_attempts": 1.1,
                    "median_tok_per_sec": 95.0,
                },
            }
            (rdir / "heldout_distilled.json").write_text(json.dumps({**base, "mode": "distilled"}), encoding="utf-8")
            (rdir / "heldout_bare.json").write_text(
                json.dumps({**base, "mode": "bare", "summary": {**base["summary"], "passed": 4, "failures": 6, "pass_rate": 40.0, "zero_failures": False}}),
                encoding="utf-8",
            )
            md = render_scoreboard(troot)
            self.assertIn("VERIFIED (0 failures)", md)
            self.assertIn("+60.0 pp", md)


if __name__ == "__main__":
    unittest.main()
