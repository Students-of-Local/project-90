"""Unit tests for med-cms1500-box24-line-reconcile (14 CMS-1500 & UB-04 standards)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "med-cms1500-box24-line-reconcile"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("med15a_render", SKILL_DIR / "scripts" / "render.py")
CHECK = _load("med15a_check", SKILL_DIR / "scripts" / "check.py")


class TestMed15aCheck(unittest.TestCase):
    def _cases(self, split: str) -> list[dict]:
        p = SKILL_DIR / "evals" / f"{split}.jsonl"
        return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]

    def test_all_eval_cases_roundtrip(self) -> None:
        for split in ("dev", "heldout"):
            cases = self._cases(split)
            self.assertGreaterEqual(len(cases), 56)
            for c in cases:
                env = json.dumps({"handler": c["task_id"], "input": json.loads(c["input"])}, separators=(",", ":"))
                rendered = RENDER.render(env)
                self.assertEqual(CHECK.check_runtime(c["input"], rendered), [], c["id"])
                self.assertEqual(CHECK.check_grade(c, rendered), [], c["id"])

    def test_mutations_and_wrong_routes_fail(self) -> None:
        cases = self._cases("dev")
        for c in cases:
            exp = json.loads(json.dumps(c["expected"]))
            exp["status"] = "invalid" if exp["status"] == "valid" else "valid"
            bad = json.dumps(exp, separators=(",", ":"))
            self.assertTrue(CHECK.check_runtime(c["input"], bad), c["id"])
            self.assertTrue(CHECK.check_grade(c, bad), c["id"])
        c0 = cases[0]
        wrong = dict(c0["expected"], task_id="med-ub04-fl4-type-of-bill-lint")
        self.assertTrue(CHECK.check_runtime(c0["input"], json.dumps(wrong)))
        self.assertTrue(CHECK.check_runtime(c0["input"], "not json"))

    def test_cms_luhn_npi_and_mbi_rules(self) -> None:
        # 1234567893 is canonical valid CMS 80840-prefixed NPI; 1234567890 fails Luhn; 3234567891 fails prefix 1/2
        for npi, want in [("1234567893", True), ("1245319599", True), ("1234567890", False), ("3234567891", False), ("1234567893\n", False)]:
            inp = {"cms1500_box17_npi": {"qualifier": "DN", "npi_17b": npi, "legacy_17a_qualifier": None, "legacy_17a_id": None}}
            out = json.loads(RENDER.render(json.dumps({"handler": "med-cms1500-box17-referring-npi", "input": inp})))
            if "\n" in npi:
                self.assertEqual(out["status"], "invalid")
            else:
                self.assertEqual(out["npi_valid"], want)
            self.assertEqual(CHECK.check_runtime(json.dumps(inp), json.dumps(out)), [])

        # MBI excludes B, I, L, O, S, Z
        for mbi, want in [("1EG4TE5MK72", True), ("1BG4TE5MK72", False), ("0EG4TE5MK72", False), ("1EG4TE5MK72\n", False)]:
            inp = {"cms1500_box1": {"selected_programs": ["Medicare"], "insured_id": mbi}}
            out = json.loads(RENDER.render(json.dumps({"handler": "med-cms1500-box1-program-check", "input": inp})))
            if "\n" in mbi:
                self.assertEqual(out["status"], "invalid")
            else:
                self.assertEqual(out["insured_id_valid"], want)
            self.assertEqual(CHECK.check_runtime(json.dumps(inp), json.dumps(out)), [])

    def test_ub04_rules_and_payer_sequence(self) -> None:
        # Newborn type 4 requires origin 5 or 6; interim freq 2/3 requires discharge status 30
        inp = {"ub04_fl14_17": {"admit_type": "4", "admit_origin": "5", "discharge_status": "30", "tob_frequency": "2"}}
        out = json.loads(RENDER.render(json.dumps({"handler": "med-ub04-fl14-17-admit-discharge", "input": inp})))
        self.assertTrue(out["pass_all"])
        self.assertEqual(CHECK.check_runtime(json.dumps(inp), json.dumps(out)), [])

        # CC 44 conflicts with inpatient TOB 011x; CC 67+68 mutually exclusive
        cc_in = {"ub04_fl18_28": {"tob": "0111", "condition_codes": ["44", "67", "68"]}}
        cc_out = json.loads(RENDER.render(json.dumps({"handler": "med-ub04-fl18-28-condition-codes", "input": cc_in})))
        self.assertEqual(cc_out["rule_conflicts"], ["cc44_inpt_tob", "cc67_68_excl"])
        self.assertFalse(cc_out["pass_all"])
        self.assertEqual(CHECK.check_runtime(json.dumps(cc_in), json.dumps(cc_out)), [])

        # Same facility & billing NPI passes (distinct_npis=False informational); swing-bed 0181 is inpatient; discontinued FL15 origin 3 rejected
        b32_in = {"cms1500_box32_33": {"facility_npi": "1234567893", "facility_zip": "15213-1234", "billing_npi": "1234567893", "billing_zip": "15213-1234", "billing_phone": "412-555-0199"}}
        b32_out = json.loads(RENDER.render(json.dumps({"handler": "med-cms1500-box32-33-facility-npi", "input": b32_in})))
        self.assertFalse(b32_out["distinct_npis"])
        self.assertTrue(b32_out["pass_all"])
        self.assertEqual(CHECK.check_runtime(json.dumps(b32_in), json.dumps(b32_out)), [])

        sb_in = {"ub04_fl4_tob": {"tob": "0181", "claim_mode": "inpatient"}}
        sb_out = json.loads(RENDER.render(json.dumps({"handler": "med-ub04-fl4-type-of-bill-lint", "input": sb_in})))
        self.assertEqual(sb_out["derived_mode"], "inpatient")
        self.assertTrue(sb_out["pass_all"])
        self.assertEqual(CHECK.check_runtime(json.dumps(sb_in), json.dumps(sb_out)), [])

        o3_in = {"ub04_fl14_17": {"admit_type": "1", "admit_origin": "3", "discharge_status": "01", "tob_frequency": "1"}}
        o3_out = json.loads(RENDER.render(json.dumps({"handler": "med-ub04-fl14-17-admit-discharge", "input": o3_in})))
        self.assertFalse(o3_out["admit_origin_valid"])
        self.assertFalse(o3_out["pass_all"])
        self.assertEqual(CHECK.check_runtime(json.dumps(o3_in), json.dumps(o3_out)), [])

        # POS 66 (PACE Center eff. Aug 1 2024) accepted; discontinued discharge status 08 rejected
        p66_in = {"cms1500_box24_lines": {"box28_total_cents": 15000, "lines": [{"line_no": 1, "dos_from": "2026-01-10", "dos_to": "2026-01-10", "pos": "66", "cpt_hcpcs": "99213", "modifiers": [], "units_hundredths": 100, "charge_cents": 15000, "rendering_npi": "1234567893"}]}}
        p66_out = json.loads(RENDER.render(json.dumps({"handler": "med-cms1500-box24-line-reconcile", "input": p66_in})))
        self.assertTrue(p66_out["pass_all"])
        self.assertEqual(CHECK.check_runtime(json.dumps(p66_in), json.dumps(p66_out)), [])

        d08_in = {"ub04_fl14_17": {"admit_type": "1", "admit_origin": "1", "discharge_status": "08", "tob_frequency": "1"}}
        d08_out = json.loads(RENDER.render(json.dumps({"handler": "med-ub04-fl14-17-admit-discharge", "input": d08_in})))
        self.assertFalse(d08_out["discharge_status_valid"])
        self.assertFalse(d08_out["pass_all"])
        self.assertEqual(CHECK.check_runtime(json.dumps(d08_in), json.dumps(d08_out)), [])

        # Box 32/33 organizational policy mode with caller-provided entity types (positive, identical, Type-1, invalid/unpaired)
        for fn, bn, fe, be, want_bt2, want_dt2, want_pass in [
            ("1234567893", "1245319599", 2, 2, True, True, True),
            ("1234567893", "1234567893", 2, 2, True, False, False),
            ("1234567893", "1245319599", 1, 2, False, False, False),
        ]:
            pm_in = {"cms1500_box32_33": {"facility_npi": fn, "facility_zip": "15213-1234", "billing_npi": bn, "billing_zip": "15213-1234", "billing_phone": "412-555-0199", "facility_entity_type": fe, "billing_entity_type": be}}
            pm_out = json.loads(RENDER.render(json.dumps({"handler": "med-cms1500-box32-33-facility-npi", "input": pm_in})))
            self.assertEqual(pm_out["both_type2"], want_bt2)
            self.assertEqual(pm_out["distinct_type2_ok"], want_dt2)
            self.assertEqual(pm_out["pass_all"], want_pass)
            self.assertEqual(CHECK.check_runtime(json.dumps(pm_in), json.dumps(pm_out)), [])
        for bad_extra in [{"facility_entity_type": 2}, {"facility_entity_type": True, "billing_entity_type": 2}, {"facility_entity_type": 3, "billing_entity_type": 2}]:
            pm_in = {"cms1500_box32_33": {"facility_npi": "1234567893", "facility_zip": "15213-1234", "billing_npi": "1245319599", "billing_zip": "15213-1234", "billing_phone": "412-555-0199", **bad_extra}}
            pm_out = json.loads(RENDER.render(json.dumps({"handler": "med-cms1500-box32-33-facility-npi", "input": pm_in})))
            self.assertEqual(pm_out["status"], "invalid")
            self.assertEqual(CHECK.check_runtime(json.dumps(pm_in), json.dumps(pm_out)), [])

        # Deferred legacy Box 25-30 route is rejected
        with self.assertRaises(ValueError):
            RENDER.render('{"handler":"med-cms1500-box25-30-balance-tie","input":{"cms1500_box25_30":{}}}')


if __name__ == "__main__":
    unittest.main()
