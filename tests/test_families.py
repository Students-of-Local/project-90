"""Test suite verifying all 50 P90 standards-verified task families, 4 toolkits, v2 schema alignment, manifests, code baselines, and decontam.

Compatible with both `.venv/bin/pytest -q` (full suite including all pinned third-party standards libs)
and bare stdlib `python3 -m unittest discover -s tests -t .` (runs manifest, catalog, O*NET DWA, v2 schema, toolkit, and decontam checks).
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
from toolkits._base import FAMILY_TO_TOOLKIT, TOOLKIT_SPEC  # noqa: E402

FAMILIES_JSON = REPO_ROOT / "registry" / "families.json"
ALL_FAMILIES = discover_families()
HAS_FAMILY_DEPS = all(
    importlib.util.find_spec(mod) is not None
    for mod in (
        "schwifty",
        "idna",
        "phonenumbers",
        "jsonpatch",
        "jsonschema",
        "openapi_spec_validator",
        "license_expression",
        "bibtexparser",
        "pycountry",
        "dateutil",
        "pymarc",
    )
)


class TestFamiliesCatalogAndManifest(unittest.TestCase):
    def test_families_catalog_v2_alignment_and_onet_dwa_verification(self) -> None:
        self.assertEqual(len(ALL_FAMILIES), 50)
        data = json.loads(FAMILIES_JSON.read_text(encoding="utf-8"))
        rows = data["families"]
        self.assertEqual([r["family_id"] for r in rows], ALL_FAMILIES)

        onet_raw = json.loads((REPO_ROOT / "families" / "_data" / "onet-31.0-dwa-iwa.json").read_text(encoding="utf-8"))
        dwa_map = {r["dwa_element_id"]: r["dwa_element_name"] for r in onet_raw["row"]}

        for row in rows:
            fid = row["family_id"]
            self.assertEqual(row["status"], "tested")
            # v2 alignment: no top-level 'onet' (would break PR #8 migrator); DWAs live in 'onet_dwas'
            self.assertNotIn("onet", row)
            self.assertEqual(row["job_kind"]["onet"], [])
            for ref in row["onet_dwas"]:
                self.assertEqual(ref["type"], "DWA")
                if ref["verified"]:
                    self.assertIn(ref["id"], dwa_map)
                    self.assertEqual(ref["title"], dwa_map[ref["id"]])

            # v2 required_inputs detector objects & send_back schema
            self.assertIsInstance(row["required_inputs"], list)
            self.assertGreaterEqual(len(row["required_inputs"]), 1)
            for ri in row["required_inputs"]:
                self.assertEqual(set(ri.keys()), {"path", "description", "detector", "required"})
                self.assertTrue(ri["required"])
                self.assertIn(ri["detector"]["kind"], {"jsonpath", "regex", "nonempty", "python"})
            sb_props = row["send_back"]["response_schema"]["properties"]
            self.assertEqual(set(sb_props.keys()), {"status", "missing", "reason"})

            # v2 file-exists checks matching src/p90/catalog_v2.py::_build_family_entry
            self.assertTrue((REPO_ROOT / row["skill"]["path"]).is_file(), f"{fid}: missing skill.path")
            self.assertTrue((REPO_ROOT / row["checker"]["path"]).is_file(), f"{fid}: missing checker.path")
            self.assertTrue((REPO_ROOT / row["instances"]["manifest_path"]).is_file(), f"{fid}: missing instances.manifest_path")
            self.assertEqual(row["instances_path"], row["instances"]["manifest_path"])

            # v2 baselines (all 5 keys) & detector-first execution.steps[0]
            self.assertEqual(
                set(row["baselines"].keys()),
                {"code_only", "bare_model", "skill_model", "code_plus_model", "tool_augmented"},
            )
            steps = row["execution"]["steps"]
            self.assertGreaterEqual(len(steps), 2)
            self.assertEqual(steps[0]["name"], "detect_required_inputs")
            self.assertEqual(steps[0]["kind"], "code")
            self.assertTrue(steps[0]["replaces_model"])
            self.assertEqual(steps[0]["script_path"], "families/_detector.py")

            # Consistency between code_solvable, llm_needed, and toolkit assignment
            self.assertEqual(row["code_solvable"], not row["llm_needed"])
            if not row["llm_needed"]:
                self.assertIn(fid, FAMILY_TO_TOOLKIT)
                self.assertIsNotNone(row["toolkit"])
                self.assertTrue((REPO_ROOT / row["toolkit"]["path"]).is_file())

            self.assertGreaterEqual(row["counts"]["public"], 120)
            self.assertGreaterEqual(row["counts"]["dev"], 20)
            self.assertGreaterEqual(row["counts"]["pool"], 100)
            self.assertGreaterEqual(row["counts"]["sealed"], 50)
            self.assertEqual(row["self_test"]["result"], "pass")
            self.assertTrue(row["self_test"]["all_instances_grade_pass"])

    def test_calculator_toolkits_structure(self) -> None:
        self.assertTrue((REPO_ROOT / "toolkits" / "setup.sh").is_file())
        self.assertTrue((REPO_ROOT / "scripts" / "p90_toolkit_route.py").is_file())
        self.assertEqual(len(TOOLKIT_SPEC), 4)
        self.assertEqual(len(FAMILY_TO_TOOLKIT), 36)
        for tk_id, ops in TOOLKIT_SPEC.items():
            tk_dir = REPO_ROOT / "toolkits" / tk_id
            for fname in ("calc.py", "check.py", "SKILL.md", "setup.sh"):
                self.assertTrue((tk_dir / fname).is_file(), f"Missing {tk_dir / fname}")
            self.assertGreaterEqual(len(ops), 5)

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
        self.assertGreaterEqual(rep["sealed_families"], 50)
        self.assertGreaterEqual(rep["sealed_instances"], 50 * 50)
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
        assert cb["code_only"]["public"] == rec["variants_code_baseline"]["before_structured"]["public"]
        if has_sealed:
            assert cb["code_only"]["sealed"] == rec["variants_code_baseline"]["before_structured"]["sealed"]
            assert cb["code_solvable"] == rec["variants_code_baseline"]["before_structured"]["code_solvable"]
