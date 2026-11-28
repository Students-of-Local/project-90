"""Test suite verifying all 41 P90 standards-verified task families, manifests, code baselines, and decontam.

Compatible with both `.venv/bin/pytest -q` (full suite including all pinned third-party standards libs)
and bare stdlib `python3 -m unittest discover -s tests -t .` (runs manifest, catalog, O*NET, and schema checks).
"""
from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path

try:
    import pytest
except ImportError:  # pragma: no cover - bare stdlib unittest environment
    pytest = None  # type: ignore[assignment]

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from p90.schema import load_jsonl as schema_load_jsonl  # noqa: E402
from scripts.p90_families import (  # noqa: E402
    INSTANCES_DIR,
    discover_families,
    get_sealed_dir,
    run_code_baseline_for_family,
    run_decontam,
    run_selftest_for_family,
    verify_manifest,
)

FAMILIES_JSON = REPO_ROOT / "registry" / "families.json"
ALL_FAMILIES = discover_families()
HAS_FAMILY_DEPS = all(
    importlib.util.find_spec(mod) is not None
    for mod in ("schwifty", "idna", "phonenumbers", "jsonpatch", "jsonschema", "openapi_spec_validator", "license_expression", "bibtexparser", "pycountry", "dateutil")
)


class TestFamiliesCatalogAndManifest(unittest.TestCase):
    def test_families_catalog_completeness_and_onet_verification(self) -> None:
        self.assertEqual(len(ALL_FAMILIES), 41)
        data = json.loads(FAMILIES_JSON.read_text(encoding="utf-8"))
        rows = data["families"]
        self.assertEqual([r["family_id"] for r in rows], ALL_FAMILIES)

        onet_raw = json.loads((REPO_ROOT / "families" / "_data" / "onet-31.0-dwa-iwa.json").read_text(encoding="utf-8"))
        iwa_map = {r["iwa_element_id"]: r["iwa_element_name"] for r in onet_raw["row"]}
        dwa_map = {r["dwa_element_id"]: r["dwa_element_name"] for r in onet_raw["row"]}

        for row in rows:
            self.assertEqual(row["status"], "tested")
            self.assertIsInstance(row["required_inputs"], list)
            self.assertGreaterEqual(len(row["required_inputs"]), 1)
            self.assertIsInstance(row["job_kinds"], list)
            self.assertGreaterEqual(len(row["job_kinds"]), 1)
            self.assertIsInstance(row["onet"], list)
            self.assertGreaterEqual(len(row["onet"]), 1)
            for ref in row["onet"]:
                if ref["verified"]:
                    table = dwa_map if ref["type"] == "DWA" else iwa_map
                    self.assertIn(ref["id"], table)
                    self.assertEqual(ref["title"], table[ref["id"]])
            self.assertGreaterEqual(row["counts"]["public"], 120)
            self.assertGreaterEqual(row["counts"]["dev"], 20)
            self.assertGreaterEqual(row["counts"]["pool"], 100)
            self.assertGreaterEqual(row["counts"]["sealed"], 50)
            self.assertEqual(row["self_test"]["result"], "pass")
            self.assertTrue(row["self_test"]["all_instances_grade_pass"])
            self.assertIsInstance(row["code_solvable"], bool)
            self.assertIsInstance(row["execution"]["steps"], list)
            self.assertGreaterEqual(len(row["execution"]["steps"]), 1)

    def test_all_public_instances_schema_compatible(self) -> None:
        for fid in ALL_FAMILIES:
            rows = schema_load_jsonl(INSTANCES_DIR / f"{fid}.jsonl")
            self.assertGreaterEqual(len(rows), 120, f"{fid} has fewer than 120 public instances")

    def test_manifest_and_merkle_root_verify(self) -> None:
        errors = verify_manifest()
        self.assertEqual(errors, [], f"Manifest verification failed: {errors}")

    def test_decontam_zero_hits_when_sealed_present(self) -> None:
        sdir = get_sealed_dir()
        if not sdir.is_dir():
            self.skipTest(f"Sealed dir not present on this machine: {sdir}")
        rep = run_decontam(sdir)
        self.assertEqual(rep["sealed_families"], 41)
        self.assertGreaterEqual(rep["sealed_instances"], 41 * 50)
        self.assertEqual(rep["hits_count"], 0, f"Decontamination hits found: {rep['hits'][:5]}")


if pytest is not None and HAS_FAMILY_DEPS:

    @pytest.mark.parametrize("family_id", ALL_FAMILIES)
    def test_family_selftest_and_instances_grade_pass(family_id: str) -> None:
        res = run_selftest_for_family(family_id, check_sealed=True)
        assert res["result"] == "pass", f"{family_id} selftest failed: {res['failures']}"
        assert res["good"] >= 5
        assert res["bad"] >= 8
        assert res["public_checked"] >= 120

    @pytest.mark.parametrize("family_id", ALL_FAMILIES)
    def test_family_code_baseline_matches_registry(family_id: str) -> None:
        data = json.loads(FAMILIES_JSON.read_text(encoding="utf-8"))
        rec = next(r for r in data["families"] if r["family_id"] == family_id)
        has_sealed = (get_sealed_dir() / f"{family_id}.jsonl").is_file()
        cb = run_code_baseline_for_family(family_id, include_sealed=has_sealed)
        assert cb["code_only"]["public"] == rec["baselines"]["code_only"]["public"]
        if has_sealed:
            assert cb["code_only"]["sealed"] == rec["baselines"]["code_only"]["sealed"]
            assert cb["code_solvable"] == rec["code_solvable"]
