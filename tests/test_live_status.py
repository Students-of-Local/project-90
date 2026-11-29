"""Behavior tests for live site/status.json generation, cache-busted logo assets, and rebuild updates."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.catalog import (  # noqa: E402
    LATEST_RESULTS_LIMIT,
    STAMPED_BRAND_ASSETS,
    build_catalog,
    build_site,
    format_headline,
    format_headline_parts,
)
from p90.cli import main as p90_main  # noqa: E402


class TestLiveStatusAndLogo(unittest.TestCase):
    def test_build_site_cli_emits_real_status_json_and_stamped_logo_assets(self) -> None:
        head_sha = subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"],
            text=True,
        ).strip()

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "site"
            rc = p90_main(["build-site", "--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)

            catalog_path = out_dir / "catalog.json"
            status_path = out_dir / "status.json"
            index_path = out_dir / "index.html"
            self.assertTrue(catalog_path.is_file())
            self.assertTrue(status_path.is_file())
            self.assertTrue(index_path.is_file())

            catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
            status = json.loads(status_path.read_text(encoding="utf-8"))

            self.assertEqual(status["build_id"], catalog["build_id"])
            self.assertRegex(status["build_id"], r"^[0-9a-f]{12}$")
            self.assertEqual(status["git_sha"], head_sha)
            self.assertRegex(status["git_sha"], r"^[0-9a-f]{40}$")
            self.assertEqual(status["generated_utc"], catalog["generated_utc"])
            self.assertEqual(status["stats"], catalog["stats"])
            for stat_key in (
                "total_tasks",
                "tasks_tested",
                "tasks_planned",
                "tasks_fulfilled",
                "certified_skills",
                "total_blind_trials",
                "total_blind_failures",
            ):
                self.assertIn(stat_key, status["stats"])

            self.assertEqual(status["latest_results_limit"], LATEST_RESULTS_LIMIT)
            latest = status["latest_results"]
            self.assertIsInstance(latest, list)
            self.assertGreaterEqual(len(latest), 4)
            self.assertLessEqual(len(latest), LATEST_RESULTS_LIMIT)

            # Verify every entry matches its real logged JSON file with no fabricated fields.
            for rec in latest:
                for key in ("task", "skill", "model", "passed", "failed", "total", "seed", "sha", "result_path"):
                    self.assertIn(key, rec)
                src_path = ROOT / rec["result_path"]
                self.assertTrue(src_path.is_file(), f"Missing source log: {src_path}")
                raw = json.loads(src_path.read_text(encoding="utf-8"))
                if rec["kind"] == "eval":
                    self.assertEqual(rec["passed"], raw["summary"]["passed"])
                    self.assertEqual(rec["failed"], raw["summary"]["failures"])
                    self.assertEqual(rec["total"], raw["summary"]["total"])
                    self.assertEqual(rec["model"], raw["model"]["model"])
                    self.assertEqual(rec["seeds"], raw["seeds"])
                    expected_seeds = sorted({t["seed"] for t in raw["trials"]})
                    self.assertEqual(rec["seed"], expected_seeds)
                    self.assertEqual(rec["sha"], raw.get("git_sha") or raw.get("sha"))
                else:
                    self.assertEqual(rec["kind"], "certify")
                    self.assertEqual(rec["passed"], raw["distilled_passed"])
                    self.assertEqual(rec["failed"], raw["distilled_failures"])
                    self.assertEqual(rec["total"], raw["distilled_total"])
                    self.assertEqual(rec["model"], raw["model"])
                    self.assertIsNone(rec["seed"])
                    self.assertIsNone(rec["sha"])

            # Verify brand assets copied and cache-busted in index.html.
            bid = status["build_id"]
            index_html = index_path.read_text(encoding="utf-8")
            self.assertIn(f'<img src="./logo.svg?v={bid}" width="32" height="32" alt="">', index_html)
            self.assertIn(f'<link rel="icon" type="image/svg+xml" href="./favicon.svg?v={bid}">', index_html)
            self.assertIn(
                f'<link rel="icon" type="image/png" sizes="32x32" href="./favicon-32.png?v={bid}">',
                index_html,
            )
            self.assertIn(
                f'<link rel="apple-touch-icon" sizes="180x180" href="./apple-touch-icon.png?v={bid}">',
                index_html,
            )
            self.assertIn(f'<script src="./app.js?v={bid}" data-build-id="{bid}" defer></script>', index_html)
            brand_match = re.search(r'<a class="brand"[^>]*>(.*?)</a>', index_html, re.DOTALL)
            self.assertIsNotNone(brand_match)
            self.assertNotIn("<svg", brand_match.group(1))

            for asset in STAMPED_BRAND_ASSETS:
                built_asset = out_dir / asset
                brand_asset = ROOT / "brand" / asset
                self.assertTrue(built_asset.is_file(), f"Missing built asset: {asset}")
                self.assertTrue(brand_asset.is_file(), f"Missing brand source asset: {asset}")
                self.assertEqual(built_asset.read_bytes(), brand_asset.read_bytes())

    def test_mutating_results_fixture_rebuilds_status_and_changes_build_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp) / "repo"
            shutil.copytree(ROOT / "registry", troot / "registry")
            shutil.copytree(ROOT / "skills", troot / "skills")
            shutil.copytree(ROOT / "results", troot / "results")
            shutil.copytree(ROOT / "site", troot / "site")

            out1 = Path(tmp) / "out1"
            sha1 = "1" * 40
            cat1 = build_site(troot, out_dir=out1, git_sha=sha1)
            st1 = json.loads((out1 / "status.json").read_text(encoding="utf-8"))

            # Mutate a real results log: introduce 1 failure and record a real commit SHA + newer timestamp.
            dist_path = troot / "results" / "conventional-commit" / "heldout_distilled.json"
            dist_data = json.loads(dist_path.read_text(encoding="utf-8"))
            dist_data["timestamp_utc"] = "2026-11-28T23:59:59Z"
            dist_data["git_sha"] = "2" * 40
            dist_data["summary"]["passed"] = 29
            dist_data["summary"]["failures"] = 1
            dist_data["summary"]["pass_rate"] = 96.67
            dist_data["summary"]["zero_failures"] = False
            dist_path.write_text(json.dumps(dist_data, indent=2) + "\n", encoding="utf-8")

            out2 = Path(tmp) / "out2"
            sha2 = "2" * 40
            cat2 = build_site(troot, out_dir=out2, git_sha=sha2)
            st2 = json.loads((out2 / "status.json").read_text(encoding="utf-8"))

            self.assertNotEqual(st1["build_id"], st2["build_id"])
            self.assertEqual(st2["build_id"], cat2["build_id"])
            self.assertEqual(st2["git_sha"], sha2)
            self.assertEqual(st2["stats"]["certified_skills"], st1["stats"]["certified_skills"] - 1)
            self.assertEqual(st2["stats"]["tasks_fulfilled"], st1["stats"]["tasks_fulfilled"] - 1)
            self.assertEqual(st2["stats"]["tasks_tested"], st1["stats"]["tasks_tested"] - 1)
            self.assertEqual(st2["stats"]["tasks_planned"], st1["stats"]["tasks_planned"] + 1)
            self.assertEqual(st2["stats"]["total_blind_trials"], st1["stats"]["total_blind_trials"] - 30)
            self.assertNotEqual(format_headline(cat1["stats"]), format_headline(cat2["stats"]))
            p2 = format_headline_parts(cat2["stats"], cat2.get("reference_student"))
            exp_fulfilled = st1["stats"]["tasks_fulfilled"] - 1
            exp_skills = st1["stats"]["certified_skills"] - 1
            exp_total = st1["stats"]["total_tasks"]
            exp_planned = st1["stats"]["tasks_planned"] + 1
            exp_task_word = "task" if exp_fulfilled == 1 else "tasks"
            exp_skill_word = "skill" if exp_skills == 1 else "skills"
            self.assertEqual(p2["primary"], f"P90 Certified: {exp_fulfilled:,} {exp_task_word}")
            self.assertEqual(
                p2["secondary"],
                f"{exp_skills:,} {exp_skill_word} · LFM3-1.7B · 0 failures on sealed held-out",
            )
            self.assertEqual(
                p2["registry"],
                f"Task registry: {exp_total:,} candidates, {exp_planned:,} awaiting tests",
            )

            top_result = st2["latest_results"][0]
            self.assertEqual(top_result["result_path"], "results/conventional-commit/heldout_distilled.json")
            self.assertEqual(top_result["passed"], 29)
            self.assertEqual(top_result["failed"], 1)
            self.assertEqual(top_result["total"], 30)
            self.assertEqual(top_result["sha"], sha2)

            idx2 = (out2 / "index.html").read_text(encoding="utf-8")
            self.assertIn(f'id="st-primary">{p2["primary"]}</span>', idx2)
            self.assertIn(f'id="st-secondary">{p2["secondary"]}</p>', idx2)
            self.assertIn(f'id="st-registry">{p2["registry"]}</span>', idx2)
            self.assertIn(f'./logo.svg?v={st2["build_id"]}', idx2)
            self.assertIn(f'./favicon.svg?v={st2["build_id"]}', idx2)
            self.assertIn(f'./app.js?v={st2["build_id"]}', idx2)

    def test_committed_site_files_and_pages_workflow_are_in_sync(self) -> None:
        cat = build_catalog(ROOT)
        bid = cat["build_id"]

        committed_status = json.loads((ROOT / "site" / "status.json").read_text(encoding="utf-8"))
        self.assertEqual(committed_status["build_id"], bid)
        self.assertEqual(committed_status["stats"], cat["stats"])
        self.assertRegex(committed_status["git_sha"] or "", r"^[0-9a-f]{40}$")

        committed_index = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        for asset in (*STAMPED_BRAND_ASSETS, "app.js"):
            self.assertIn(f"./{asset}?v={bid}", committed_index)

        pages_yml = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
        self.assertIn("branches: [main]", pages_yml)
        self.assertNotIn("paths:", pages_yml)
        self.assertIn("python3 -m p90 build-site", pages_yml)

    def test_theme_toggle_uses_inline_sun_moon_svgs_without_text_labels(self) -> None:
        index_html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
        btn_match = re.search(
            r'<button\b[^>]*\bid="theme-toggle"[^>]*>(.*?)</button>',
            index_html,
            re.DOTALL,
        )
        self.assertIsNotNone(btn_match, "site/index.html must contain #theme-toggle button")
        btn_html = btn_match.group(0)
        btn_body = btn_match.group(1)
        self.assertIn('type="button"', btn_html)
        self.assertNotIn("onclick=", btn_html.lower())
        self.assertIn('class="theme-icon theme-icon-sun"', btn_body)
        self.assertIn('class="theme-icon theme-icon-moon"', btn_body)
        self.assertEqual(btn_body.count("<svg"), 2)
        self.assertEqual(btn_body.count('aria-hidden="true"'), 2)
        self.assertEqual(btn_body.count('stroke="currentColor"'), 2)
        visible_text = re.sub(r"<[^>]+>", "", btn_body).strip()
        self.assertEqual(visible_text, "")

        app_js = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
        init_theme_match = re.search(
            r"function initTheme\(\)\s*\{(.*?)\n\}\n\ninitTheme\(\);",
            app_js,
            re.DOTALL,
        )
        self.assertIsNotNone(init_theme_match, "site/app.js must define initTheme()")
        init_theme_src = init_theme_match.group(1)
        self.assertNotIn("textContent", init_theme_src)
        self.assertIn('const THEME_KEY = "p90-theme";', app_js)
        self.assertIn('btn.setAttribute("title", label)', init_theme_src)
        self.assertIn('btn.setAttribute("aria-label", label)', init_theme_src)
        self.assertIn('btn.setAttribute("aria-pressed", String(isDark))', init_theme_src)
        self.assertIn('sunIcon.toggleAttribute("hidden", !isDark)', init_theme_src)
        self.assertIn('moonIcon.toggleAttribute("hidden", isDark)', init_theme_src)
        self.assertIn('"Switch to light mode"', init_theme_src)
        self.assertIn('"Switch to dark mode"', init_theme_src)


if __name__ == "__main__":
    unittest.main()
