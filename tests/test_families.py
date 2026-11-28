"""Test suite verifying all 55 P90 standards-verified task families, 4 toolkits, bundled script-runner, scriptable ledger, v2 schema alignment, manifests, code baselines, and decontam.

Compatible with both `.venv/bin/pytest -q` (full suite including all pinned third-party standards libs)
and bare stdlib `python3 -m unittest discover -s tests -t .` (runs manifest, catalog, O*NET DWA, v2 schema, toolkit, script-runner, ledger, and decontam checks).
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
        self.assertEqual(len(ALL_FAMILIES), 55)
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
        self.assertEqual(len(FAMILY_TO_TOOLKIT), 40)
        for tk_id, ops in TOOLKIT_SPEC.items():
            tk_dir = REPO_ROOT / "toolkits" / tk_id
            for fname in ("calc.py", "check.py", "SKILL.md", "setup.sh"):
                self.assertTrue((tk_dir / fname).is_file(), f"Missing {tk_dir / fname}")
            self.assertGreaterEqual(len(ops), 5)

    def test_bundled_script_runner_catalog_and_dispatch(self) -> None:
        from toolkits.script_runner_loader import load_script_runner

        sr_dir = REPO_ROOT / "toolkits" / "script-runner"
        for fname in ("SKILL.md", "catalog.json", "run.py", "setup.sh"):
            self.assertTrue((sr_dir / fname).is_file(), f"Missing {sr_dir / fname}")

        runner = load_script_runner()
        cat = runner.load_catalog()
        fresh = runner.build_catalog(REPO_ROOT)
        self.assertEqual(cat, fresh, "toolkits/script-runner/catalog.json drifted from build_catalog()")
        self.assertEqual(cat["operations_count"], 40)
        self.assertEqual(cat["toolkits_count"], 4)
        for op in cat["operations"]:
            for key in ("id", "family_id", "toolkit", "args_schema", "script_path", "setup", "required_inputs"):
                self.assertIn(key, op)
            self.assertTrue((REPO_ROOT / op["script_path"]).is_file())

        # Retriever finds right op for messy text cues
        cands = runner.retrieve_candidates("Please compute the git branch name for ticket_id PROJ-42 with prefix feat", cat, top_k=5)
        self.assertIn("git_branch_slug", [c["id"] for c in cands])

        # Detector-first send-back on missing required_input
        sb_raw = runner.dispatch("git_branch_slug", {"branch_type": "feat", "ticket_id": "PROJ-42", "issue_title": None, "max_length": 48}, catalog=cat)
        sb = json.loads(sb_raw)
        self.assertEqual(sb["status"], "needs_more_data")
        self.assertEqual(sb["missing"], ["issue_title"])

        # Deterministic execution on complete args
        slug = runner.dispatch(
            "git_branch_slug",
            {"branch_type": "feat", "ticket_id": "PROJ-42", "issue_title": "Add OAuth2 PKCE Login!", "max_length": 48},
            catalog=cat,
        )
        self.assertEqual(slug, "feat/proj-42-add-oauth2-pkce-login")

    def test_binary_classifier_scoring_paths(self) -> None:
        from scripts.p90_toolkit_route import run_binary_classifier

        # Scripted mock model covering true_accept_pass, true_accept_arg_fail,
        # false_accept_wrong_op, false_reject, true_reject, false_accept_negative
        call_idx = {"n": 0}
        # 2 positives (branch-name-gen, gtin-check-digit) x 2 cases + 2 negatives (split-bill-calc, incoterms-code-extract) x 1 case
        def mock_infer(_sys: str, user_prompt: str, _seed: int, _mt: int) -> str:
            i = call_idx["n"]
            call_idx["n"] += 1
            if "branch-name" in user_prompt.lower() or "ticket" in user_prompt.lower() or "prefix" in user_prompt.lower():
                if i == 0:
                    return json.dumps({"decision": "decline", "reason": "forced_false_reject"})
                return json.dumps({"decision": "run", "op": "gtin_check", "args": {"code": "123"}})
            if "gtin" in user_prompt.lower() or "barcode" in user_prompt.lower() or "upc" in user_prompt.lower() or "ean" in user_prompt.lower():
                return json.dumps({"decision": "run", "op": "gtin_check", "args": {"code": "bad-not-a-gtin"}})
            # Negatives: one true_reject, one false_accept_negative
            if "incoterms" in user_prompt.lower() or "fob" in user_prompt.lower() or "cif" in user_prompt.lower() or "purchase order" in user_prompt.lower() or "trade contract" in user_prompt.lower():
                return json.dumps({"decision": "run", "op": "budget_variance", "args": {}})
            return json.dumps({"decision": "decline", "reason": "needs_model_reasoning"})

        rep = run_binary_classifier(
            endpoint=None,
            model="mock-lfm3",
            variant="messy",
            split="dev",
            seed=1,
            limit_per_family=2,
            top_k=8,
            infer_fn=mock_infer,
            families_subset=["branch-name-gen", "gtin-check-digit", "incoterms-code-extract", "split-bill-calc"],
        )
        self.assertEqual(rep["positives_n"], 4)
        self.assertEqual(rep["negatives_n"], 4)
        self.assertGreaterEqual(rep["false_rejects"], 1)
        self.assertGreaterEqual(rep["false_accept_wrong_op"], 1)
        self.assertGreaterEqual(rep["false_accept_negative"], 1)
        self.assertGreaterEqual(rep["true_rejects"], 1)
        self.assertEqual(rep["false_accepts"], rep["false_accept_negative"] + rep["false_accept_wrong_op"])

    def test_scriptable_ledger_matches_generator_and_catalog_wiring(self) -> None:
        from p90.catalog import build_catalog
        from scripts.p90_scriptable_ledger import LEDGER_JSON_PATH, LEDGER_MD_PATH, build_ledger, render_markdown

        ledger = build_ledger(REPO_ROOT)
        self.assertEqual(
            LEDGER_JSON_PATH.read_text(encoding="utf-8"),
            json.dumps(ledger, indent=2, ensure_ascii=False) + "\n",
            "registry/scriptable.json drifted from scripts/p90_scriptable_ledger.py",
        )
        self.assertEqual(
            LEDGER_MD_PATH.read_text(encoding="utf-8"),
            render_markdown(ledger),
            "docs/SCRIPTABLE.md drifted from scripts/p90_scriptable_ledger.py",
        )
        ids = [r["id"] for r in ledger["rows"]]
        self.assertEqual(len(ids), len(set(ids)), "Duplicate row ids in registry/scriptable.json")
        t = ledger["totals"]
        self.assertEqual(t["built_families_tested"], 55)
        self.assertEqual(t["scriptable_count"], 40)
        self.assertEqual(t["scriptable_on_messy_count"], 35)
        self.assertEqual(t["model_only_denominator_families"], 15)
        self.assertTrue(t["scriptable_excluded_from_90pct_model_claim"])

        cat = build_catalog(REPO_ROOT)
        self.assertEqual(cat["stats"]["scriptable"]["scriptable_count"], 40)
        self.assertEqual(cat["stats"]["scriptable"]["model_only_denominator_families"], 15)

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
