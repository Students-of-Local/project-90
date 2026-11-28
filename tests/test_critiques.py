"""Tests for Project 90 critiques generator, OBJECTIONS/CRITIQUES validation, and catalog licenses."""
from __future__ import annotations

import copy
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.catalog import build_catalog  # noqa: E402
from p90.clairvoyance import (  # noqa: E402
    ALLOWED_CARD_KEYS,
    VALID_BASELINE_MATCHES,
    VALID_CLASS_BASES,
    VALID_CLASSES,
    compute_clairvoyance_stats,
    render_limitations_paragraph_md,
    render_reclassification_log_md,
    render_summary_md,
    validate_clairvoyance_artifacts,
)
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
        self.assertEqual(len(replies), 20)
        for rep in replies:
            self.assertIn(rep["verdict"], VALID_VERDICTS)
            self.assertIn(rep["status"], VALID_STATUSES)

    def test_new_clairvoyance_posts_present_and_quote_verified(self) -> None:
        _, _, posts_by_id = load_critiques_data(ROOT)
        self.assertIn("2126673559972114936", posts_by_id)
        self.assertIn("2126673845310349677", posts_by_id)
        self.assertIn("2126663650383454487", posts_by_id)
        self.assertEqual(posts_by_id["2126673559972114936"]["handle"], "technomantics")
        self.assertEqual(posts_by_id["2126673845310349677"]["handle"], "baney75")
        self.assertEqual(posts_by_id["2126663650383454487"]["handle"], "baney75")
        self.assertIn("Depends on your use cases. Tap the cards to see more.", posts_by_id["2126673559972114936"]["text"])
        self.assertIn("a combo of both scripts for the models to run and skills and prompts", posts_by_id["2126663650383454487"]["text"])

    def test_question_1_lead_scripts_vs_models_citations(self) -> None:
        critiques, _, _ = load_critiques_data(ROOT)
        q1 = critiques["questions"][0]
        self.assertEqual(q1["number"], 1)
        obj_md = (ROOT / "docs" / "OBJECTIONS.md").read_text(encoding="utf-8")
        # Verify Q1 leads the document and cites verified PR #8 (d915157) and PR #3 (736c058) facts
        self.assertLess(obj_md.index("## Question 1."), obj_md.index("## Question 2."))
        for token in (
            "d915157",
            "736c058",
            "3/1,010 (0.30%)",
            "36",
            "14",
            "31 of 41",
            "5 of 9",
            "46/125",
            "8/55",
            "69/100",
            "0.6965",
            "81/100",
            "0.5069",
            "16/16",
            "18/18",
            "0/16",
            "0/18",
            "not yet measured, no number claimed",
            "2126663650383454487",
        ):
            self.assertIn(token, obj_md, f"Missing expected Q1 verified fact token {token!r} in OBJECTIONS.md")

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


class TestClairvoyanceExhibitClassification(unittest.TestCase):
    def test_cards_json_counts_and_factual_fields_only(self) -> None:
        cdir = ROOT / "docs" / "critiques" / "clairvoyance"
        cards = json.loads((cdir / "cards.json").read_text(encoding="utf-8"))
        self.assertEqual(len(cards), 200)
        self.assertEqual([c["num"] for c in cards], list(range(1, 201)))
        self.assertEqual(sum(len(c["outcomes"]) for c in cards), 600)
        for c in cards:
            self.assertEqual(set(c.keys()), ALLOWED_CARD_KEYS)
            for forbidden in ("desc", "human", "similar"):
                self.assertNotIn(forbidden, c)

        self.assertEqual(
            Counter(c["fit"] for c in cards),
            Counter({"automate": 12, "assist": 113, "both": 75}),
        )
        self.assertEqual(
            Counter(c["domain"] for c in cards),
            Counter(
                {
                    "Administration & HR": 19,
                    "Customer & Marketing": 20,
                    "Education & Media": 20,
                    "Engineering & Industry": 20,
                    "Finance & Legal": 21,
                    "Government & Social": 20,
                    "Healthcare": 20,
                    "Logistics & Agriculture": 20,
                    "Retail & Hospitality": 20,
                    "Software & IT": 20,
                }
            ),
        )

    def test_outcomes_classified_invariants_and_measured_baselines(self) -> None:
        cdir = ROOT / "docs" / "critiques" / "clairvoyance"
        data = json.loads((cdir / "outcomes-classified.json").read_text(encoding="utf-8"))
        self.assertTrue(data.get("model_drafted_unreviewed"))
        outcomes = data["outcomes"]
        self.assertEqual(len(outcomes), 600)

        by_bid = {b["baseline_id"]: b for b in data["baselines_measured"]}
        self.assertEqual(len(by_bid), 18)
        self.assertIs(by_bid["numeric_anomaly_detect"]["script_revised_after_failure"], True)
        for bid, b in by_bid.items():
            self.assertIn(b["script_revised_after_failure"], {True, False, "unknown"}, bid)
            self.assertGreaterEqual(b["dev_n"], 30, bid)
            self.assertGreaterEqual(b["val_n"], 30, bid)
            self.assertEqual(b["val_distinct_n"], 35, bid)
            self.assertTrue(b["val_seed_source"], bid)
            if bid != "wcag_html_audit":
                self.assertEqual(b["dev_val_overlap"], 0, bid)

        by_pair = {(r["card_num"], r["outcome_idx"]): r for r in outcomes}
        for row in outcomes:
            self.assertIn(row["class"], VALID_CLASSES)
            self.assertIn(row["class_basis"], VALID_CLASS_BASES)
            bmatch = row.get("baseline_match")
            if bmatch is not None:
                self.assertIn(bmatch, VALID_BASELINE_MATCHES)
                self.assertTrue(row.get("baseline_match_reason"))
            if row["class"] == "no_llm_needed":
                self.assertEqual(row["class_basis"], "measured_baseline")
                self.assertEqual(bmatch, "direct")
                self.assertIsNone(row.get("proxy_baseline"))
                self.assertFalse(row.get("scriptable_candidate_unmeasured"))
                b = row["baseline"]
                self.assertIsInstance(b, dict)
                self.assertGreaterEqual(b["dev_n"], 30)
                self.assertEqual(b["dev_failures"], 0)
                self.assertGreaterEqual(b["val_n"], 30)
                self.assertEqual(b["val_failures"], 0)
                self.assertTrue((ROOT / b["script_path"]).is_file())
            if bmatch == "pattern_proxy":
                self.assertEqual(row["class"], "small_model_skill_or_tool")
                self.assertNotEqual(row["class"], "no_llm_needed")
                self.assertEqual(row["class_basis"], "rubric_triage")
                self.assertTrue(row.get("scriptable_candidate_unmeasured"))
                self.assertIsNone(row.get("baseline"))
                pb = row.get("proxy_baseline")
                self.assertIsInstance(pb, dict)
                self.assertGreaterEqual(pb["dev_n"], 30)
                self.assertGreaterEqual(pb["val_n"], 30)
            if row.get("scriptable_candidate_unmeasured"):
                self.assertEqual(row["class"], "small_model_skill_or_tool")
                self.assertEqual(row["class_basis"], "rubric_triage")

        # Audit Pass A explicit proxy examples must never be no_llm_needed
        for pair in ((146, 2), (97, 3), (18, 2), (44, 1), (172, 2)):
            self.assertEqual(by_pair[pair]["baseline_match"], "pattern_proxy", pair)
            self.assertEqual(by_pair[pair]["class"], "small_model_skill_or_tool", pair)
            self.assertTrue(by_pair[pair]["scriptable_candidate_unmeasured"], pair)

        # Audit Pass B explicit bounded-solver and structured-filter/templating examples
        for pair in ((169, 3), (150, 1), (163, 1), (20, 3), (96, 1), (153, 1), (168, 1)):
            self.assertEqual(by_pair[pair]["class"], "small_model_skill_or_tool", pair)
            self.assertTrue(by_pair[pair]["scriptable_candidate_unmeasured"], pair)
        for pair in ((9, 1), (155, 3)):
            self.assertEqual(by_pair[pair]["class"], "small_model_skill_or_tool", pair)
            self.assertTrue(by_pair[pair]["scriptable_candidate_unmeasured"], pair)

    def test_clairvoyance_summary_matches_recomputed_json_and_zero_drift(self) -> None:
        errors = validate_clairvoyance_artifacts(ROOT)
        self.assertEqual(errors, [], f"Clairvoyance validation failed: {errors}")

        cdir = ROOT / "docs" / "critiques" / "clairvoyance"
        cards = json.loads((cdir / "cards.json").read_text(encoding="utf-8"))
        data = json.loads((cdir / "outcomes-classified.json").read_text(encoding="utf-8"))
        stats = compute_clairvoyance_stats(data, cards)
        summary_text = (cdir / "SUMMARY.md").read_text(encoding="utf-8")
        reclass_text = (cdir / "RECLASSIFICATION-LOG.md").read_text(encoding="utf-8")
        objections_text = (ROOT / "docs" / "OBJECTIONS.md").read_text(encoding="utf-8")
        critiques_text = (ROOT / "docs" / "CRITIQUES.md").read_text(encoding="utf-8")

        self.assertEqual(summary_text, render_summary_md(data, cards))
        self.assertEqual(reclass_text, render_reclassification_log_md(data))
        for cls in VALID_CLASSES:
            self.assertIn(f"| `{cls}` | {stats['class_counts'][cls]} |", summary_text)
        self.assertIn(f"**{stats['mapped_cards_count']} / 200**", summary_text)
        self.assertIn(f"**{stats['unmapped_cards_count']} / 200**", summary_text)

        # Limitations paragraph (a)-(d) including prior 200/600 overstatement and direct/proxy counts
        lim = render_limitations_paragraph_md(stats)
        for doc_name, doc_text in (
            ("SUMMARY.md", summary_text),
            ("OBJECTIONS.md", objections_text),
            ("CRITIQUES.md", critiques_text),
        ):
            self.assertIn(lim, doc_text, f"Missing audit limitations paragraph in {doc_name}")
            self.assertIn("200/600", doc_text, f"Missing prior 200/600 disclosure in {doc_name}")
            self.assertIn(f"{stats['direct_baseline_count']}/600", doc_text, f"Missing direct count in {doc_name}")
            self.assertIn(f"{stats['pattern_proxy_count']}/600", doc_text, f"Missing proxy count in {doc_name}")
            self.assertIn("second seed from the same generator, not independent data", doc_text, doc_name)
        self.assertNotIn("refuted on the tested", objections_text)


if __name__ == "__main__":
    unittest.main()
