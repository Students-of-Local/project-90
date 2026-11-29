"""Unit tests for Clopper-Pearson statistical bounds, llm_needed code-first gate, tools_allowed, and replication packaging."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.catalog_v2 import show_catalog_entry, validate_catalog_v2  # noqa: E402
from p90.cli import build_parser  # noqa: E402
from p90.replicate import build_replication_package  # noqa: E402
from p90.stats import clopper_pearson_upper  # noqa: E402

HAS_JSONSCHEMA = importlib.util.find_spec("jsonschema") is not None


class TestStatsAndReplication(unittest.TestCase):
    def test_clopper_pearson_upper_exact_values(self) -> None:
        # Exact closed form for 0/10 at alpha=0.05: 1 - 0.05^(1/10) = 0.258866...
        ub_10 = clopper_pearson_upper(0, 10, alpha=0.05)
        self.assertAlmostEqual(ub_10, 0.2589, places=4)
        # Exact closed form for 0/30 at alpha=0.05: 1 - 0.05^(1/30) = 0.095034...
        ub_30 = clopper_pearson_upper(0, 30, alpha=0.05)
        self.assertAlmostEqual(ub_30, 0.095034, places=4)
        # 0/100 at alpha=0.05: 1 - 0.05^(1/100) = 0.029513...
        ub_100 = clopper_pearson_upper(0, 100, alpha=0.05)
        self.assertAlmostEqual(ub_100, 0.029513, places=4)
        # 1/30 at alpha=0.05: known exact upper 95% bound is ~0.1486
        ub_1_30 = clopper_pearson_upper(1, 30, alpha=0.05)
        self.assertAlmostEqual(ub_1_30, 0.1486, places=3)
        # n/n -> 1.0
        self.assertEqual(clopper_pearson_upper(10, 10, alpha=0.05), 1.0)
        # Monotonicity in failures
        self.assertLess(clopper_pearson_upper(0, 50), clopper_pearson_upper(1, 50))
        self.assertLess(clopper_pearson_upper(1, 50), clopper_pearson_upper(5, 50))
        with self.assertRaises(ValueError):
            clopper_pearson_upper(0, 0)
        with self.assertRaises(ValueError):
            clopper_pearson_upper(11, 10)

    @unittest.skipUnless(HAS_JSONSCHEMA, "jsonschema not installed in this Python interpreter")
    def test_code_only_zero_failures_requires_llm_needed_false(self) -> None:
        entry = show_catalog_entry("conventional-commit", ROOT)
        mutated = json.loads(json.dumps(entry))
        mutated["llm_needed"] = True
        mutated["baselines"]["code_only"] = {
            "feasible": True,
            "solution_path": "baselines/code_only/conventional-commit.py",
            "solution_sha256": "0" * 64,
            "set": "certification",
            "n": 100,
            "pass": 100,
            "failures": 0,
            "pass_rate": 100.0,
            "notes": "0 failures",
        }
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text(json.dumps({"entries": [mutated]}), encoding="utf-8")
            errors = validate_catalog_v2(ROOT, path=bad, check_urls=False)
            self.assertTrue(
                any("llm_needed" in e for e in errors),
                f"Expected llm_needed=false enforcement error, got: {errors}",
            )

        mutated["llm_needed"] = False
        with tempfile.TemporaryDirectory() as tmp:
            ok = Path(tmp) / "ok.json"
            ok.write_text(json.dumps({"entries": [mutated]}), encoding="utf-8")
            errors = validate_catalog_v2(ROOT, path=ok, check_urls=False)
            self.assertEqual(errors, [], f"Expected llm_needed=false to pass, got: {errors}")

    def test_tools_dispatch_works_deterministically(self) -> None:
        sys.path.insert(0, str(ROOT / "tools"))
        import commit_tools  # type: ignore
        import invoice_tools  # type: ignore

        diff = "diff --git a/docs/guide.md b/docs/guide.md\n--- a/docs/guide.md\n+++ b/docs/guide.md\n@@ -1,1 +1,2 @@\n+# Hi\n"
        info = commit_tools.dispatch("inspect_diff", {}, {"id": "t1", "input": diff})
        self.assertEqual(info["path_implied_type"], "docs")
        self.assertFalse(info["breaking_required"])

        math_res = invoice_tools.dispatch(
            "calculate_invoice_math",
            {"items": [{"qty": 2, "unit_price": 14.5}, {"qty": 1, "unit_price": 38.0}], "tax": 5.36, "discount": 0.0},
            {},
        )
        self.assertEqual(math_res["subtotal"], 67.0)
        self.assertEqual(math_res["total"], 72.36)

    def test_replicate_cli_parser_and_package_builder(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["replicate", "conventional-commit", "--replay", "--concurrency", "4"])
        self.assertEqual(args.cmd, "replicate")
        self.assertTrue(args.replay)
        self.assertEqual(args.concurrency, 4)

        # Test package build on an existing code_only result without mutating repo
        code_only_files = sorted((ROOT / "results" / "e2e" / "conventional-commit").glob("*-code_only.json"))
        if code_only_files:
            pkg, _ = build_replication_package(str(code_only_files[-1]), root=ROOT, write=False)
            self.assertEqual(pkg["cert_id"], "conventional-commit")
            self.assertEqual(len(pkg["model"]["gguf_sha256"]), 64)
            self.assertIn("replay_command", pkg)
            self.assertEqual(pkg["artifacts"]["sealed_reveal_procedure"], "REPLICATION.md#sealed-held-out-reveal-procedure")


if __name__ == "__main__":
    unittest.main()
