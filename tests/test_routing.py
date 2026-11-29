"""Unit tests for catalog index, BM25 deterministic router, paraphrase generator, and routing metrics."""
from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.cli import build_parser  # noqa: E402
from p90.route_eval_gen import generate_routing_eval_sets, max_ngram_overlap  # noqa: E402
from p90.routing import BM25Router, _parse_routed_id, compute_routing_metrics, load_catalog_index  # noqa: E402


class TestCatalogDiscovery(unittest.TestCase):
    def test_bm25_router_deterministic_and_no_match(self) -> None:
        entries = [
            {
                "id": "conventional-commit",
                "domain": "dev-git",
                "name": "Conventional Commit message from git diff",
                "synonyms": ["git", "commit", "diff", "conventional commits"],
                "description": "Convert a git diff into a Conventional Commits 1.0.0 header.",
                "status": "tested",
            },
            {
                "id": "invoice-extract",
                "domain": "data-extract",
                "name": "Invoice text to cent-verified JSON",
                "synonyms": ["invoice", "billing", "accounting", "json"],
                "description": "Extract vendor, invoice ID, date, currency, line items, and total.",
                "status": "tested",
            },
            {
                "id": "alpha-tie",
                "domain": "demo",
                "name": "Widget parser",
                "synonyms": ["widget"],
                "description": "Parse widget record.",
                "status": "planned",
            },
            {
                "id": "beta-tie",
                "domain": "demo",
                "name": "Widget parser",
                "synonyms": ["widget"],
                "description": "Parse widget record.",
                "status": "planned",
            },
        ]
        router = BM25Router(entries, threshold=2.0)
        res = router.route("git commit diff conventional", k=3)
        self.assertEqual(res["decision"], "conventional-commit")
        self.assertFalse(res["no_match"])

        # Deterministic tie-break by id ascending
        tie = router.route("widget parser", k=2, threshold=0.1)
        self.assertEqual([c["id"] for c in tie["candidates"]], ["alpha-tie", "beta-tie"])

        # Deterministic exact-key matches (id, job name, unambiguous synonym)
        ex_id = router.route("conventional-commit", k=3)
        self.assertEqual(ex_id["decision"], "conventional-commit")
        self.assertEqual(ex_id["match_type"], "exact_id")

        ex_name = router.route("Invoice text to cent-verified JSON", k=3)
        self.assertEqual(ex_name["decision"], "invoice-extract")
        self.assertEqual(ex_name["match_type"], "exact_name")

        ex_syn = router.route("conventional commits", k=3)
        self.assertEqual(ex_syn["decision"], "conventional-commit")
        self.assertEqual(ex_syn["match_type"], "exact_synonym")

        # Unrelated query yields no_match
        ooc = router.route("compose Shakespearean tragedy about Mars lighthouse", k=3)
        self.assertEqual(ooc["decision"], "no_match")
        self.assertEqual(ooc["match_type"], "no_match")
        self.assertTrue(ooc["no_match"])

    def test_parse_routed_id(self) -> None:
        allowed = {"conventional-commit", "invoice-extract"}
        self.assertEqual(_parse_routed_id('{"id": "invoice-extract"}', allowed), "invoice-extract")
        self.assertEqual(_parse_routed_id('{"id": "no_match"}', allowed), "no_match")
        self.assertEqual(_parse_routed_id('{"id": "invented-slug"}', allowed), "no_match")

    def test_routing_metrics_calculation(self) -> None:
        recs = [
            {"expected": "a", "predicted": "a"},
            {"expected": "b", "predicted": "a"},       # wrong entry
            {"expected": "no_match", "predicted": "no_match"},
            {"expected": "no_match", "predicted": "b"}, # wrong entry + missed no_match
        ]
        m = compute_routing_metrics(recs)
        self.assertEqual(m["top1_accuracy"], 50.0)
        self.assertEqual(m["in_catalog_top1_accuracy"], 50.0)
        self.assertEqual(m["no_match_precision"], 100.0)
        self.assertEqual(m["no_match_recall"], 50.0)
        self.assertEqual(m["wrong_entry_count"], 2)
        self.assertEqual(m["wrong_entry_rate"], 50.0)

    def test_ngram_overlap_helper(self) -> None:
        self.assertEqual(max_ngram_overlap("one two three four", "one two three five", n=3), 1)
        self.assertEqual(max_ngram_overlap("alpha beta gamma", "delta epsilon zeta", n=3), 0)

    def test_route_eval_generator_permissions_and_low_overlap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp) / "repo"
            troot.mkdir()
            (troot / "registry").mkdir()
            (troot / "registry" / "catalog.v2.json").write_text(
                (ROOT / "registry" / "catalog.v2.json").read_text(encoding="utf-8"),
                encoding="utf-8",
            )
            sealed_dir = Path(tmp) / "sealed"
            commit = generate_routing_eval_sets(troot, in_catalog_per_split=10, seed=7, sealed_dir=sealed_dir)
            self.assertEqual(commit["counts"]["in_catalog"], 10)
            self.assertEqual(commit["counts"]["out_of_catalog"], 10)
            self.assertLessEqual(commit["max_3gram_overlap"], 1)
            sealed_file = sealed_dir / "routing-heldout.jsonl"
            self.assertTrue(sealed_file.is_file())
            self.assertEqual(stat.S_IMODE(os.stat(sealed_dir).st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(os.stat(sealed_file).st_mode), 0o600)

    def test_tool_skill_not_discovered_for_certification(self) -> None:
        from p90.schema import discover_skills
        from p90.security import scan_path

        self.assertNotIn("catalog-route", discover_skills(ROOT))
        self.assertNotIn("_tools", discover_skills(ROOT))
        sec = scan_path(ROOT / "skills" / "_tools" / "catalog-route", strict=True)
        self.assertTrue(sec.passed, f"Tool skill failed security scan: {sec.findings}")

    def test_cli_routing_subcommands_parse(self) -> None:
        p = build_parser()
        self.assertEqual(p.parse_args(["catalog", "index"]).catalog_cmd, "index")
        self.assertEqual(p.parse_args(["route", "git", "commit", "-k", "5", "--json"]).cmd, "route")
        self.assertEqual(p.parse_args(["route-eval"]).cmd, "route-eval")


if __name__ == "__main__":
    unittest.main()
