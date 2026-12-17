"""Unit tests for skills/hr-pwfa-predictable-accomm-qa."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "hr-pwfa-predictable-accomm-qa"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_hr_pwfa_predictable_accomm_qa", SKILL_DIR / "scripts" / "render.py")
C = _load("c_hr_pwfa_predictable_accomm_qa", SKILL_DIR / "scripts" / "check.py")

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

    def test_null_payload_matches_empty_object_missing_fields(self) -> None:
        for rk, tid in R.KEY_TO_TASK.items():
            out_null = json.loads(R.render(json.dumps({"handler": tid, "input": {rk: None}}, separators=(",", ":"))))
            out_empty = json.loads(R.render(json.dumps({"handler": tid, "input": {rk: {}}}, separators=(",", ":"))))
            self.assertEqual(out_null["status"], "needs_more_data")
            self.assertTrue(out_null["missing"], msg=tid)
            self.assertEqual(out_null, out_empty, msg=tid)

    def test_resume_blind_pii_actually_redacts(self) -> None:
        inp = {"hr-resume-blind-pii-redact": {"candidate_name": "Jane Doe", "resume_text": "Skills: Python, Jane Doe\n- Jane Doe built billing (jane.doe@example.com, 555-123-4567)"}}
        raw = json.dumps(inp, separators=(",", ":"))
        out = R.render(json.dumps({"handler": "hr-resume-blind-pii-redact", "input": inp}, separators=(",", ":")))
        self.assertEqual(C.check_runtime(raw, out), [])
        doc = json.loads(out)
        self.assertEqual(doc["skills"], ["Python"])
        self.assertTrue(doc["pii_redacted"] and doc["pii_residue"] == 0)
        joined = " ".join(doc["skills"] + doc["role_bullets"])
        for leaked in ("Jane", "Doe", "jane.doe@example.com", "555-123-4567"):
            self.assertNotIn(leaked, joined)

    def test_inactive_text_rejects_active_status_claim(self) -> None:
        cases = [
            ("hr-resume-finra-crd-extract", {"text": "CRD 123456 Series 7 NY inactive", "crd": "123456", "series_csv": "7", "registrations_csv": "NY:active"}),
            ("hr-resume-legal-bar-admissions", {"text": "Admitted NY 2018 inactive", "admissions_csv": "NY|2018|active"}),
        ]
        for tid, payload in cases:
            inp = {tid: payload}
            raw = json.dumps(inp, separators=(",", ":"))
            out = R.render(json.dumps({"handler": tid, "input": inp}, separators=(",", ":")))
            self.assertEqual(C.check_runtime(raw, out), [])
            self.assertEqual(json.loads(out), {"error": "bad_input", "status": "invalid", "task_id": tid})

if __name__ == "__main__":
    unittest.main()
