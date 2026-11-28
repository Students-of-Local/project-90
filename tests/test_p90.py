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

    def test_counts_are_computed_from_shards_not_hardcoded(self) -> None:
        import shutil
        from p90.catalog import (
            build_site,
            format_headline,
            format_headline_parts,
            format_readme_badge_line,
            format_readme_summary_line,
            sync_readme_counts,
        )

        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            (troot / "registry" / "domains").mkdir(parents=True)
            shutil.copytree(ROOT / "skills" / "conventional-commit", troot / "skills" / "conventional-commit")
            shutil.copytree(ROOT / "results" / "conventional-commit", troot / "results" / "conventional-commit")

            # Base registry: 2 tasks across 2 domains (1 certified, 1 open)
            (troot / "registry" / "tasks.json").write_text(
                json.dumps(
                    {
                        "tasks": [
                            {"id": "conventional-commit", "domain": "alpha", "title": "Commit", "fulfilled_by": "skills/conventional-commit"},
                            {"id": "open-base", "domain": "beta", "title": "Open base", "fulfilled_by": None},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            # Domain shard: 3 tasks across 2 additional domains (1 tested via instances+selftest, 1 failed selftest, 1 open)
            (troot / "registry" / "domains" / "shard-one.json").write_text(
                json.dumps(
                    {
                        "tasks": [
                            {
                                "id": "tested-draft",
                                "domain": "gamma",
                                "title": "Tested draft",
                                "instances_count": 12,
                                "checker_self_test_passed": True,
                            },
                            {
                                "id": "untested-failed-selftest",
                                "domain": "gamma",
                                "title": "Failed selftest",
                                "instances_count": 12,
                                "checker_self_test_passed": False,
                            },
                            {"id": "open-shard", "domain": "delta", "title": "Open shard", "fulfilled_by": None},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            (troot / "site").mkdir()
            (troot / "site" / "index.html").write_text(
                '<html><body>'
                '<span class="meter-primary" id="st-primary">Loading...</span>'
                '<p class="meter-secondary" id="st-secondary"></p>'
                '<span class="meter-meta" id="st-trials"></span>'
                '<div class="meter-fill" id="st-bar" style="width: 2%"></div>'
                '<span class="meter-registry" id="st-registry"></span>'
                '<script src="./app.js" defer></script></body></html>\n',
                encoding="utf-8",
            )
            (troot / "site" / "app.js").write_text("console.log('v1');\n", encoding="utf-8")
            (troot / "README.md").write_text(
                "  <!-- p90:scope-badge:start -->\n  stale\n  <!-- p90:scope-badge:end -->\n"
                "<!-- p90:status-summary:start -->\nstale\n<!-- p90:status-summary:end -->\n",
                encoding="utf-8",
            )

            cat1 = build_site(troot, out_dir=troot / "site")
            s1 = cat1["stats"]
            self.assertEqual(s1["total_tasks"], 5)
            self.assertEqual(s1["tasks_tested"], 2)
            self.assertEqual(s1["tasks_planned"], 3)
            self.assertEqual(s1["tasks_fulfilled"], 1)
            self.assertEqual(s1["certified_skills"], 1)
            self.assertEqual(s1["domains_count"], 4)
            expected_headline_1 = "P90 Certified: 1 task (1 skill) · 3 awaiting tests"
            self.assertEqual(format_headline(s1), expected_headline_1)
            parts1 = format_headline_parts(s1, cat1.get("reference_student"))
            self.assertEqual(parts1["primary"], "P90 Certified: 1 task")
            self.assertEqual(parts1["secondary"], "1 skill · LFM3-1.7B · 0 failures on sealed held-out")
            self.assertEqual(parts1["trials"], "30 blind trials · 0 failures")
            self.assertEqual(parts1["registry"], "Task registry: 5 candidates, 3 awaiting tests")

            idx1 = (troot / "site" / "index.html").read_text(encoding="utf-8")
            self.assertIn(f'id="st-primary">{parts1["primary"]}</span>', idx1)
            self.assertIn(f'id="st-secondary">{parts1["secondary"]}</p>', idx1)
            self.assertIn(f'id="st-trials">{parts1["trials"]}</span>', idx1)
            self.assertIn(f'id="st-registry">{parts1["registry"]}</span>', idx1)
            self.assertIn(f'./app.js?v={cat1["build_id"]}', idx1)
            self.assertIn(f'data-build-id="{cat1["build_id"]}"', idx1)

            headers = (troot / "site" / "_headers").read_text(encoding="utf-8")
            self.assertIn("Cache-Control: public, max-age=60, must-revalidate", headers)
            self.assertIn("/catalog.json", headers)
            self.assertIn("/app.js", headers)

            sb1 = render_scoreboard(troot)
            self.assertIn(expected_headline_1, sb1)
            self.assertIn("5 across 4 domains", sb1)
            self.assertNotIn("across 8 domains", sb1)
            self.assertNotIn("121", sb1)
            self.assertNotIn("1010", sb1)

            sync_readme_counts(troot, cat1)
            readme1 = (troot / "README.md").read_text(encoding="utf-8")
            self.assertIn(format_readme_badge_line(s1), readme1)
            self.assertIn(format_readme_summary_line(s1), readme1)

            # Adding a second shard dynamically updates counts, headline, scoreboard, and build_id
            (troot / "registry" / "domains" / "shard-two.json").write_text(
                json.dumps(
                    {
                        "tasks": [
                            {"id": "extra-1", "domain": "epsilon", "title": "Extra 1"},
                            {"id": "extra-2", "domain": "epsilon", "title": "Extra 2"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            cat2 = build_site(troot, out_dir=troot / "site")
            s2 = cat2["stats"]
            self.assertEqual(s2["total_tasks"], 7)
            self.assertEqual(s2["tasks_tested"], 2)
            self.assertEqual(s2["tasks_planned"], 5)
            self.assertEqual(s2["domains_count"], 5)
            self.assertNotEqual(cat1["build_id"], cat2["build_id"])

            expected_headline_2 = "P90 Certified: 1 task (1 skill) · 5 awaiting tests"
            parts2 = format_headline_parts(s2, cat2.get("reference_student"))
            self.assertEqual(parts2["registry"], "Task registry: 7 candidates, 5 awaiting tests")
            idx2 = (troot / "site" / "index.html").read_text(encoding="utf-8")
            self.assertIn(f'id="st-primary">{parts2["primary"]}</span>', idx2)
            self.assertIn(f'id="st-registry">{parts2["registry"]}</span>', idx2)
            self.assertIn(f'./app.js?v={cat2["build_id"]}', idx2)

            sb2 = render_scoreboard(troot)
            self.assertIn("7 across 5 domains", sb2)
            self.assertIn(expected_headline_2, sb2)

    def test_repo_outputs_match_computed_stats_and_headline(self) -> None:
        from p90.catalog import (
            format_headline,
            format_headline_parts,
            format_readme_badge_line,
            format_readme_summary_line,
        )

        cat = build_catalog(ROOT)
        s = cat["stats"]
        self.assertEqual(s["tasks_tested"] + s["tasks_planned"], s["total_tasks"])
        self.assertGreater(s["domains_count"], 8)
        headline = format_headline(s)
        parts = format_headline_parts(s, cat.get("reference_student"))

        index_html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        self.assertIn(
            '<p class="hypothesis">It is hypothesized that 90% of repetitive tasks can be done by small models like LFM3 1.7B.</p>',
            index_html,
        )
        self.assertNotIn("This hypothesis is currently being tested.", index_html)
        self.assertIn(f'id="st-primary">{parts["primary"]}</span>', index_html)
        self.assertIn(f'id="st-secondary">{parts["secondary"]}</p>', index_html)
        self.assertIn(f'id="st-trials">{parts["trials"]}</span>', index_html)
        self.assertIn(f'id="st-registry">{parts["registry"]}</span>', index_html)
        self.assertIn(f'./app.js?v={cat["build_id"]}', index_html)

        sb_source = (ROOT / "src" / "p90" / "scoreboard.py").read_text(encoding="utf-8")
        self.assertNotIn("across 8 domains", sb_source)

        sb_md = render_scoreboard(ROOT)
        self.assertIn(headline, sb_md)
        self.assertIn(f"{s['total_tasks']:,} across {s['domains_count']} domains", sb_md)
        self.assertNotIn("across 8 domains", sb_md)

        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(format_readme_badge_line(s), readme)
        self.assertIn(format_readme_summary_line(s), readme)


if __name__ == "__main__":
    unittest.main()
