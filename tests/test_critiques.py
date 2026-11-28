"""Tests for Project 90 critiques generator, OBJECTIONS/CRITIQUES validation, and catalog licenses."""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.catalog import build_catalog  # noqa: E402
from p90.cli import build_parser  # noqa: E402
from p90.critiques import (  # noqa: E402
    VALID_STATUSES,
    VALID_VERDICTS,
    check_critiques_docs,
    format_utc_and_et,
    load_critiques_data,
    render_objections_md,
    strip_source_notes_section,
    validate_critiques_data,
)


class TestCritiquesAndObjections(unittest.TestCase):
    def test_cli_parses_critiques_subcommands(self) -> None:
        parser = build_parser()
        ns_build = parser.parse_args(["critiques", "build"])
        self.assertEqual(ns_build.cmd, "critiques")
        self.assertEqual(ns_build.critiques_action, "build")
        ns_check = parser.parse_args(["critiques", "check"])
        self.assertEqual(ns_check.critiques_action, "check")

    def test_utc_to_et_conversion(self) -> None:
        utc1, et1 = format_utc_and_et("2026-11-28T13:04:25Z")
        self.assertEqual(utc1, "2026-11-28 13:04:25 UTC")
        self.assertEqual(et1, "2026-11-28 8:04:25 AM ET")

        utc2, et2 = format_utc_and_et("2026-11-28T07:23:09Z")
        self.assertEqual(utc2, "2026-11-28 07:23:09 UTC")
        self.assertEqual(et2, "2026-11-28 2:23:09 AM ET")

    def test_committed_critiques_check_passes(self) -> None:
        errors = check_critiques_docs(ROOT)
        self.assertEqual(errors, [], f"p90 critiques check failed: {errors}")

    def test_every_non_baney75_post_is_classified(self) -> None:
        critiques, snapshot, _posts = load_critiques_data(ROOT)
        non_author = {
            str(p["id"]) for p in snapshot["posts"] if p["handle"].lower() != "baney75"
        }
        in_objections = {
            str(qt["post_id"])
            for q in critiques["questions"]
            for obj in q["objections"]
            for qt in obj.get("quotes", [])
        }
        in_appendix_a = {str(item["post_id"]) for item in critiques["appendix_a"]}
        self.assertEqual(non_author - (in_objections | in_appendix_a), set())

    def test_objections_body_has_no_handles_or_post_ids(self) -> None:
        _, _, posts_by_id = load_critiques_data(ROOT)
        obj_md = (ROOT / "docs" / "OBJECTIONS.md").read_text(encoding="utf-8")
        outside = strip_source_notes_section(obj_md)
        for pid, post in posts_by_id.items():
            self.assertNotIn(pid, outside, f"Post ID {pid} leaked outside Source notes")
            self.assertNotIn(f"@{post['handle']}", outside, f"Handle @{post['handle']} leaked outside Source notes")

    def test_all_verdicts_and_statuses_valid(self) -> None:
        critiques, _, _ = load_critiques_data(ROOT)
        replies = [rep for q in critiques["questions"] for rep in q["replies"]]
        self.assertEqual(len(replies), 19)
        for rep in replies:
            self.assertIn(rep["verdict"], VALID_VERDICTS)
            self.assertIn(rep["status"], VALID_STATUSES)

    def test_negative_corrupted_quote_fails_validation(self) -> None:
        critiques, snapshot, posts_by_id = load_critiques_data(ROOT)
        bad = copy.deepcopy(critiques)
        bad["questions"][0]["objections"][0]["quotes"][0]["quote"] = "Not actually in the snapshot text"
        md = render_objections_md(bad, posts_by_id)
        errors = validate_critiques_data(bad, snapshot, posts_by_id, md)
        self.assertTrue(any("exact contiguous substring" in e for e in errors), errors)

    def test_negative_leaked_handle_and_post_id_fail_validation(self) -> None:
        critiques, snapshot, posts_by_id = load_critiques_data(ROOT)
        md = render_objections_md(critiques, posts_by_id)
        leaked = md.replace("## Question 1.", "## Question 1. @technomantics 2126663504933638481")
        errors = validate_critiques_data(critiques, snapshot, posts_by_id, leaked)
        self.assertTrue(any("@handle" in e for e in errors), errors)
        self.assertTrue(any("snapshot post id" in e for e in errors), errors)

    def test_negative_rebutted_with_evidence_requires_evidence(self) -> None:
        critiques, snapshot, posts_by_id = load_critiques_data(ROOT)
        bad = copy.deepcopy(critiques)
        bad["questions"][0]["replies"][0]["status"] = "rebutted_with_evidence"
        bad["questions"][0]["replies"][0]["evidence"] = []
        md = render_objections_md(bad, posts_by_id)
        errors = validate_critiques_data(bad, snapshot, posts_by_id, md)
        self.assertTrue(any("rebutted_with_evidence" in e for e in errors), errors)

    def test_negative_invalid_verdict_and_status_fail_validation(self) -> None:
        critiques, snapshot, posts_by_id = load_critiques_data(ROOT)
        bad = copy.deepcopy(critiques)
        bad["questions"][0]["replies"][0]["verdict"] = "bogus"
        bad["questions"][0]["replies"][0]["status"] = "bogus_status"
        # Pass a valid rendered md so we test verdict/status validation specifically
        md = render_objections_md(critiques, posts_by_id)
        errors = validate_critiques_data(bad, snapshot, posts_by_id, md)
        self.assertTrue(any("invalid verdict" in e for e in errors), errors)
        self.assertTrue(any("invalid status" in e for e in errors), errors)

    def test_negative_missing_snapshot_post_fails_validation(self) -> None:
        critiques, snapshot, posts_by_id = load_critiques_data(ROOT)
        bad = copy.deepcopy(critiques)
        bad["appendix_a"] = bad["appendix_a"][1:]
        md = render_objections_md(bad, posts_by_id)
        errors = validate_critiques_data(bad, snapshot, posts_by_id, md)
        self.assertTrue(any("Unclassified non-@baney75" in e for e in errors), errors)


class TestCatalogModelLicenses(unittest.TestCase):
    def test_catalog_and_built_site_models_have_four_license_keys(self) -> None:
        required_keys = {"name", "version", "url", "commercial_terms"}
        cat = build_catalog(ROOT)
        self.assertIn("license_note", cat)
        self.assertIsInstance(cat["license_note"], str)
        self.assertIn("LFM Open License v1.0", cat["license_note"])
        self.assertIn("models", cat)
        self.assertGreaterEqual(len(cat["models"]), 3)
        for model in cat["models"]:
            lic = model.get("license")
            self.assertIsInstance(lic, dict)
            self.assertTrue(required_keys.issubset(lic.keys()), f"Missing license keys in {model}")
            for k in required_keys:
                self.assertTrue(isinstance(lic[k], str) and lic[k].strip(), f"Empty license.{k} in {model}")
            for extra in ("id_on_hub", "canonical_url", "license_file_sha256", "verified_utc"):
                self.assertTrue(model.get(extra), f"Missing {extra} in {model}")

        site_cat_path = ROOT / "site" / "catalog.json"
        site_cat = json.loads(site_cat_path.read_text(encoding="utf-8"))
        self.assertIn("license_note", site_cat)
        self.assertIn("models", site_cat)
        self.assertGreaterEqual(len(site_cat["models"]), 3)
        for model in site_cat["models"]:
            lic = model.get("license") or {}
            self.assertTrue(required_keys.issubset(lic.keys()), f"site/catalog.json missing license keys in {model}")


if __name__ == "__main__":
    unittest.main()
