"""Unit tests for the p90 schema validator, search, certification gate, and scoreboard."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.backends import _parse_params_b, strip_think_tags  # noqa: E402
from p90.catalog import build_catalog, evaluate_certification, search_catalog  # noqa: E402
from p90.cli import build_parser  # noqa: E402
from p90.runner import _strip_frontmatter  # noqa: E402
from p90.schema import discover_skills, validate_repo  # noqa: E402
from p90.scoreboard import render_scoreboard  # noqa: E402
from p90.site_docs import DOC_SPECS, render_site_docs  # noqa: E402


class TestP90Core(unittest.TestCase):
    def test_repo_validates_cleanly(self) -> None:
        errors = validate_repo(ROOT)
        self.assertEqual(errors, [], f"Repo validation failed: {errors}")
        skills = discover_skills(ROOT)
        self.assertIn("conventional-commit", skills)
        self.assertIn("invoice-extract", skills)

    def test_portable_p90_meta_skill_exists(self) -> None:
        p90_skill = ROOT / "skill" / "SKILL.md"
        self.assertTrue(p90_skill.is_file())
        text = p90_skill.read_text(encoding="utf-8")
        self.assertIn("name: P90", text)
        self.assertIn("p90 search", text)
        self.assertIn("NOT", text)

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
        self.assertEqual(parser.parse_args(["verify"]).cmd, "verify")
        self.assertEqual(parser.parse_args(["search", "git", "commit"]).cmd, "search")
        self.assertEqual(parser.parse_args(["certify", "conventional-commit"]).cmd, "certify")
        self.assertEqual(parser.parse_args(["build-site"]).cmd, "build-site")

    def test_official_skills_pass_p90_certification(self) -> None:
        for sid in ("conventional-commit", "invoice-extract"):
            rep = evaluate_certification(sid, ROOT, official=True)
            self.assertTrue(rep.certified, f"{sid} failed certification: {rep.reasons}")
            self.assertTrue(rep.security_passed)
            self.assertEqual(rep.distilled_failures, 0)
            self.assertLessEqual(rep.parameter_count_b or 99.0, 3.0)
            self.assertIn("Monorepo skill in Students-of-Local/project-90", rep.safety_note)

    def test_third_party_cert_disclaimer_never_claims_safety(self) -> None:
        rep = evaluate_certification("conventional-commit", ROOT, official=False)
        self.assertTrue(rep.certified)
        self.assertFalse(rep.official)
        self.assertIn("NOT vetted for security/safety", rep.safety_note)

    def test_certification_rejects_nonzero_failures_and_over_3b(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            # Copy conventional-commit skill into temp repo
            import shutil

            shutil.copytree(ROOT / "skills" / "conventional-commit", troot / "skills" / "conventional-commit")
            rdir = troot / "results" / "conventional-commit"
            rdir.mkdir(parents=True)
            bare = json.loads((ROOT / "results" / "conventional-commit" / "heldout_bare.json").read_text(encoding="utf-8"))
            dist = json.loads((ROOT / "results" / "conventional-commit" / "heldout_distilled.json").read_text(encoding="utf-8"))
            dist["summary"]["failures"] = 1
            dist["summary"]["zero_failures"] = False
            dist["model"]["parameter_count_b"] = 7.0
            (rdir / "heldout_bare.json").write_text(json.dumps(bare), encoding="utf-8")
            (rdir / "heldout_distilled.json").write_text(json.dumps(dist), encoding="utf-8")

            rep = evaluate_certification("conventional-commit", troot, official=False)
            self.assertFalse(rep.certified)
            joined = "\n".join(rep.reasons)
            self.assertIn("0 failures", joined)
            self.assertIn("toaster cap", joined)

    def test_search_catalog_finds_certified_skills_first(self) -> None:
        cat = build_catalog(ROOT)
        self.assertEqual(cat["stats"]["certified_skills"], 2)
        self.assertEqual(cat["stats"]["tasks_fulfilled"], 3)
        self.assertGreaterEqual(cat["stats"]["total_tasks"], 100)
        self.assertEqual(cat["stats"]["total_blind_failures"], 0)

        hits = search_catalog(cat, "git commit message")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["id"], "conventional-commit")
        self.assertTrue(hits[0]["p90_certified"])

        inv_hits = search_catalog(cat, "extract receipts to json", certified_only=True)
        self.assertTrue(inv_hits)
        self.assertIn(inv_hits[0]["id"], {"receipt-extract", "invoice-extract"})
        self.assertEqual(inv_hits[0]["fulfilled_by_skill"], "invoice-extract")

        none_hits = search_catalog(cat, "quantum gravity tensor", certified_only=True)
        self.assertEqual(none_hits, [])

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
                    "passed": 30,
                    "total": 30,
                    "failures": 0,
                    "pass_rate": 100.0,
                    "zero_failures": True,
                    "avg_attempts": 1.1,
                    "median_tok_per_sec": 95.0,
                },
            }
            (rdir / "heldout_distilled.json").write_text(json.dumps({**base, "mode": "distilled"}), encoding="utf-8")
            (rdir / "heldout_bare.json").write_text(
                json.dumps(
                    {
                        **base,
                        "mode": "bare",
                        "summary": {**base["summary"], "passed": 12, "failures": 18, "pass_rate": 40.0, "zero_failures": False},
                    }
                ),
                encoding="utf-8",
            )
            md = render_scoreboard(troot)
            self.assertIn("P90 CERTIFIED (0 failures)", md)
            self.assertIn("+60.0 pp", md)

    def test_site_docs_render_cleanly_without_theme_button(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            written = render_site_docs(ROOT, out_dir)
            self.assertEqual(len(written), len(DOC_SPECS))
            for path in written:
                html_text = path.read_text(encoding="utf-8")
                self.assertIn('<link rel="stylesheet" href="./styles.css">', html_text)
                self.assertNotIn("theme-toggle", html_text)
                self.assertNotIn("\n---\nname:", html_text)
                self.assertIn('href="./p90-skill.html"', html_text)
                self.assertIn('href="./lfm3-optimizer.html"', html_text)
                self.assertIn('href="./security.html"', html_text)

        index_html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("theme-toggle", index_html)
        self.assertIn('href="./p90-skill.html"', index_html)
        self.assertIn('href="./lfm3-optimizer.html"', index_html)
        self.assertIn('href="./security.html"', index_html)


if __name__ == "__main__":
    unittest.main()
