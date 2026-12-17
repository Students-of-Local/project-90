"""Unit tests for skills/med-icd10cm-unacceptable-principal."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "med-icd10cm-unacceptable-principal"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_med_icd10cm_unacceptable_principal", SKILL_DIR / "scripts" / "render.py")
C = _load("c_med_icd10cm_unacceptable_principal", SKILL_DIR / "scripts" / "check.py")

class TestSkillCheck(unittest.TestCase):
    def test_all_dev_cases_render_and_grade(self) -> None:
        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertGreaterEqual(len(rows), 20)
        for row in rows:
            env = json.dumps({"handler": row["task_id"], "input": json.loads(row["input"])}, separators=(",", ":"))
            out = R.render(env)
            self.assertEqual(C.check_runtime(row["input"], out), [], msg=row["id"])
            self.assertEqual(C.check_grade(row, out), [], msg=row["id"])

    def test_negative_mutations_fail_check(self) -> None:
        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        sample = next(r for r in rows if r["expected"]["status"] == "valid")
        bad = dict(sample["expected"])
        bad["status"] = "invalid"
        self.assertTrue(C.check_runtime(sample["input"], json.dumps(bad)))
        self.assertTrue(C.check_grade(sample, json.dumps(bad)))
        self.assertTrue(C.check_runtime(sample["input"], "not json"))

    def test_hardening_bad_shapes_and_types(self) -> None:
        for rk, tid in R.KEY_TO_TASK.items():
            for bad_payload in (None, [], "str", {"__unexpected__": 1}):
                raw = json.dumps({rk: bad_payload}, separators=(",", ":"))
                env = json.dumps({"handler": tid, "input": {rk: bad_payload}}, separators=(",", ":"))
                out = R.render(env)
                self.assertEqual(C.check_runtime(raw, out), [])

    def test_cli_entrypoints(self) -> None:
        rows = [json.loads(ln) for ln in (SKILL_DIR / "evals" / "dev.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        case = rows[0]
        env = json.dumps({"handler": case["task_id"], "input": json.loads(case["input"])}, separators=(",", ":"))
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            ef, cf, of = tdp / "env.json", tdp / "case.json", tdp / "out.json"
            ef.write_text(env, encoding="utf-8")
            cf.write_text(json.dumps(case), encoding="utf-8")
            pr = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "render.py"), "--input", str(ef)], capture_output=True, text=True, check=True)
            of.write_text(pr.stdout, encoding="utf-8")
            for mode in ("runtime", "grade"):
                pc = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "check.py"), "--mode", mode, "--case", str(cf), "--output", str(of)], capture_output=True, text=True, check=True)
                self.assertEqual(pc.stdout.strip(), "PASS")

    def test_pcs_root_operations_b_u_x_y(self) -> None:
        cases = [
            ("0DBJ0ZZ", "Excision"),
            ("0BU107Z", "Supplement"),
            ("0HX0XZZ", "Transfer"),
            ("0TY00Z0", "Transplantation"),
        ]
        for code, expected_op in cases:
            inp = {"med-icd10pcs-medsurg-axis-lookup": {"code": code}}
            raw = json.dumps(inp, separators=(",", ":"))
            env = json.dumps({"handler": "med-icd10pcs-medsurg-axis-lookup", "input": inp}, separators=(",", ":"))
            out = R.render(env)
            self.assertEqual(C.check_runtime(raw, out), [])
            doc = json.loads(out)
            self.assertEqual(doc["status"], "valid")
            self.assertEqual(doc["root_operation"], expected_op)

    def test_msdrg_7char_dotted_and_trailing_dot_rejection(self) -> None:
        valid_inp = {
            "med-msdrg-grouper-input-check": {
                "age": 65, "sex": "F", "discharge_status": "home", "length_of_stay": 3,
                "principal_dx": "S72.001A", "secondary_dx": ["I10"], "procedures": [],
            }
        }
        raw_v = json.dumps(valid_inp, separators=(",", ":"))
        out_v = R.render(json.dumps({"handler": "med-msdrg-grouper-input-check", "input": valid_inp}, separators=(",", ":")))
        self.assertEqual(C.check_runtime(raw_v, out_v), [])
        self.assertEqual(json.loads(out_v)["status"], "valid")

        bad_inp = {
            "med-msdrg-grouper-input-check": {
                "age": 65, "sex": "F", "discharge_status": "home", "length_of_stay": 3,
                "principal_dx": "I10.", "secondary_dx": ["E11.9"], "procedures": [],
            }
        }
        raw_b = json.dumps(bad_inp, separators=(",", ":"))
        out_b = R.render(json.dumps({"handler": "med-msdrg-grouper-input-check", "input": bad_inp}, separators=(",", ":")))
        self.assertEqual(C.check_runtime(raw_b, out_b), [])
        self.assertEqual(json.loads(out_b)["status"], "invalid")

    def test_ascii_digits_reject_unicode_superscripts(self) -> None:
        mips_inp = {
            "med-mips-cpt2-g-code-completeness": {
                "eligible_encounters": [{"id": "e1", "cpt": "99213", "icd": "E11.9"}],
                "submitted_codes": [{"encounter": "e1", "code": "\u00b2\u00b2\u00b2\u00b2F"}],
            }
        }
        raw_m = json.dumps(mips_inp, separators=(",", ":"))
        out_m = R.render(json.dumps({"handler": "med-mips-cpt2-g-code-completeness", "input": mips_inp}, separators=(",", ":")))
        self.assertEqual(C.check_runtime(raw_m, out_m), [])
        self.assertEqual(json.loads(out_m)["status"], "invalid")

        mod51_inp = {
            "med-multiple-surgery-51-100-50-calc": {
                "procedures": [{"cpt": "\u00b29213", "fee_cents": 10000, "mod51_exempt": False}],
            }
        }
        raw_51 = json.dumps(mod51_inp, separators=(",", ":"))
        out_51 = R.render(json.dumps({"handler": "med-multiple-surgery-51-100-50-calc", "input": mod51_inp}, separators=(",", ":")))
        self.assertEqual(C.check_runtime(raw_51, out_51), [])
        self.assertEqual(json.loads(out_51)["status"], "invalid")

    def test_medigap_unmet_part_b_deductible(self) -> None:
        for plan, exp_pay, exp_res in (("F", 20000, 0), ("G", 0, 20000), ("N", 0, 20000)):
            inp = {"med-medigap-plan-g-n-cob-calc": {"plan": plan, "allowed_cents": 20000, "part_b_ded_remaining_cents": 24000, "pr_balance_cents": 20000, "service_type": "office"}}
            raw = json.dumps(inp, separators=(",", ":"))
            out = R.render(json.dumps({"handler": "med-medigap-plan-g-n-cob-calc", "input": inp}, separators=(",", ":")))
            self.assertEqual(C.check_runtime(raw, out), [])
            doc = json.loads(out)
            self.assertEqual((doc["medigap_payment_cents"], doc["patient_residual_cents"]), (exp_pay, exp_res))

if __name__ == "__main__":
    unittest.main()
