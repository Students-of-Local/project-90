"""Pytest suite verifying all 41 P90 standards-verified task families, manifests, code baselines, and decontam."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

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


def test_families_catalog_completeness_and_onet_verification() -> None:
    assert len(ALL_FAMILIES) == 41, f"Expected 41 families, found {len(ALL_FAMILIES)}"
    data = json.loads(FAMILIES_JSON.read_text(encoding="utf-8"))
    rows = data["families"]
    assert [r["family_id"] for r in rows] == ALL_FAMILIES

    onet_raw = json.loads((REPO_ROOT / "families" / "_data" / "onet-31.0-dwa-iwa.json").read_text(encoding="utf-8"))
    iwa_map = {r["iwa_element_id"]: r["iwa_element_name"] for r in onet_raw["row"]}
    dwa_map = {r["dwa_element_id"]: r["dwa_element_name"] for r in onet_raw["row"]}

    for row in rows:
        assert row["status"] == "tested"
        assert isinstance(row["required_inputs"], list) and len(row["required_inputs"]) >= 1
        assert isinstance(row["job_kinds"], list) and len(row["job_kinds"]) >= 1
        assert isinstance(row["onet"], list) and len(row["onet"]) >= 1
        for ref in row["onet"]:
            if ref["verified"]:
                table = dwa_map if ref["type"] == "DWA" else iwa_map
                assert ref["id"] in table, f"Unknown O*NET {ref['type']} id {ref['id']}"
                assert ref["title"] == table[ref["id"]], f"O*NET title mismatch for {ref['id']}"
        assert row["counts"]["public"] >= 120
        assert row["counts"]["dev"] >= 20
        assert row["counts"]["pool"] >= 100
        assert row["counts"]["sealed"] >= 50
        assert row["self_test"]["result"] == "pass"
        assert row["self_test"]["all_instances_grade_pass"] is True
        assert isinstance(row["code_solvable"], bool)
        assert isinstance(row["execution"]["steps"], list) and len(row["execution"]["steps"]) >= 1


@pytest.mark.parametrize("family_id", ALL_FAMILIES)
def test_family_selftest_and_instances_grade_pass(family_id: str) -> None:
    res = run_selftest_for_family(family_id, check_sealed=True)
    assert res["result"] == "pass", f"{family_id} selftest failed: {res['failures']}"
    assert res["good"] >= 5
    assert res["bad"] >= 8
    assert res["public_checked"] >= 120
    # Verify schema.py load_jsonl compatibility
    rows = schema_load_jsonl(INSTANCES_DIR / f"{family_id}.jsonl")
    assert len(rows) == res["public_checked"]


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


def test_manifest_and_merkle_root_verify() -> None:
    errors = verify_manifest()
    assert errors == [], f"Manifest verification failed: {errors}"


def test_decontam_zero_hits_when_sealed_present() -> None:
    sdir = get_sealed_dir()
    if not sdir.is_dir():
        pytest.skip(f"Sealed dir not present on this machine: {sdir}")
    rep = run_decontam(sdir)
    assert rep["sealed_families"] == 41
    assert rep["sealed_instances"] >= 41 * 50
    assert rep["hits_count"] == 0, f"Decontamination hits found: {rep['hits'][:5]}"
