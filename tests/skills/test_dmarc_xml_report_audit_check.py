"""Unit tests for skills/dmarc-xml-report-audit."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "dmarc-xml-report-audit"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_dmarc_xml_report_audit", SKILL_DIR / "scripts" / "render.py")
C = _load("c_dmarc_xml_report_audit", SKILL_DIR / "scripts" / "check.py")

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

    def test_sieve_rule_escaping_and_control_char_rejection(self) -> None:
        inj_payload = {
            "email-folder-rules": {
                "rule": "if subject contains 'x\" { redirect \"evil@example.com\"; } if header :contains \"Subject\" \"y' file into 'Archive'",
                "samples": [{"mid": "m1", "frm": "a@b.com", "subj": "hello", "want": False}],
            }
        }
        raw = json.dumps(inj_payload, separators=(",", ":"))
        env = json.dumps({"handler": "email-folder-rules", "input": inj_payload}, separators=(",", ":"))
        out = R.render(env)
        self.assertEqual(C.check_runtime(raw, out), [])
        doc = json.loads(out)
        self.assertEqual(doc["status"], "valid")
        self.assertIn('\\"', doc["script"])
        self.assertNotIn('" { redirect "', doc["script"])

        ctrl_payload = {
            "email-folder-rules": {
                "rule": "if subject contains 'bad\nvalue' file into 'Archive'",
                "samples": [{"mid": "m1", "frm": "a@b.com", "subj": "hello", "want": False}],
            }
        }
        raw_c = json.dumps(ctrl_payload, separators=(",", ":"))
        env_c = json.dumps({"handler": "email-folder-rules", "input": ctrl_payload}, separators=(",", ":"))
        out_c = R.render(env_c)
        self.assertEqual(C.check_runtime(raw_c, out_c), [])
        self.assertEqual(json.loads(out_c)["status"], "invalid")

    def test_thunderbird_filter_rejects_delimiters_and_del(self) -> None:
        for bad_val in ("x) OR (subject,contains,invoice", "bad\x7fdel"):
            inp = {"email-client-filter-xml": {"format": "thunderbird", "rules": [{"field": "from", "value": bad_val, "action": "delete"}]}}
            raw = json.dumps(inp, separators=(",", ":"))
            out = R.render(json.dumps({"handler": "email-client-filter-xml", "input": inp}, separators=(",", ":")))
            self.assertEqual(C.check_runtime(raw, out), [])
            self.assertEqual(json.loads(out)["status"], "invalid")

if __name__ == "__main__":
    unittest.main()
