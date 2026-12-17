"""Unit tests for skills/med-ltch-site-neutral-blend-calc."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "med-ltch-site-neutral-blend-calc"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_med_ltch_site_neutral_blend_calc", SKILL_DIR / "scripts" / "render.py")
C = _load("c_med_ltch_site_neutral_blend_calc", SKILL_DIR / "scripts" / "check.py")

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

    def test_mbi_cms_rules_and_ncpdp_ascii_digits(self) -> None:
        for bad_mbi in ("1LG4TE5MK72", "1EG4TE59K72", "1EG4TE5MKA2"):
            raw = json.dumps({"med-medicare-mbi-format-validator": {"mbi": bad_mbi}}, separators=(",", ":"))
            out = json.loads(R.render(json.dumps({"handler": "med-medicare-mbi-format-validator", "input": json.loads(raw)})))
            self.assertEqual(out["status"], "invalid")
            self.assertEqual(C.check_runtime(raw, json.dumps(out)), [])
        raw_ok = json.dumps({"med-medicare-mbi-format-validator": {"mbi": "1EG4TE5MK72"}}, separators=(",", ":"))
        out_ok = json.loads(R.render(json.dumps({"handler": "med-medicare-mbi-format-validator", "input": json.loads(raw_ok)})))
        self.assertEqual((out_ok["status"], out_ok["mbi_valid"]), ("valid", True))
        self.assertEqual(C.check_runtime(raw_ok, json.dumps(out_ok)), [])
        for bad_nid in ("\u00b2\u00b2\u00b2\u00b2\u00b2\u00b2\u00b2", "\uff10\uff11\uff10\uff10\uff10\uff10\uff18"):
            raw_n = json.dumps({"med-ncpdp-provider-id-7digit-luhn": {"ncpdp_id": bad_nid, "state": "AL", "directory_state": "AL"}}, separators=(",", ":"))
            out_n = json.loads(R.render(json.dumps({"handler": "med-ncpdp-provider-id-7digit-luhn", "input": json.loads(raw_n)})))
            self.assertEqual(out_n["status"], "invalid")
            self.assertEqual(C.check_runtime(raw_n, json.dumps(out_n)), [])

if __name__ == "__main__":
    unittest.main()
