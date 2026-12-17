"""Unit tests for skills/fin-tres-13week-actual-variance."""
from __future__ import annotations
import importlib.util, json, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "fin-tres-13week-actual-variance"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

R = _load("r_fin_tres_13week_actual_variance", SKILL_DIR / "scripts" / "render.py")
C = _load("c_fin_tres_13week_actual_variance", SKILL_DIR / "scripts" / "check.py")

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

    def test_r1_strict_router_envelope_rejects_unwrapped_and_bad_keys(self) -> None:
        for bad_inp in (
            {"forecast_cents": 100, "actual_cents": 100, "timing_cents": 0},
            {"typo_key": {}},
            [],
        ):
            env = json.dumps({"handler": "fin-tres-13week-actual-variance", "input": bad_inp})
            with self.assertRaises(ValueError):
                R.render(env)

    def test_r2_waterfall_monotonicity_and_notional_pool_netting(self) -> None:
        # 1. Waterfall: monotone across 399996 -> 400000 and post-senior A conversion check
        tid1 = "fin-tres-exit-liq-pref-waterfall"
        rk1 = next(k for k, v in R.KEY_TO_TASK.items() if v == tid1)
        o1a = {rk1: {"x": 399996, "si": 100000, "ss": 250, "sm": 100, "sc": 300, "ai": 0, "ash": 0, "am": 100, "ac": 0, "bi": 0, "bsh": 0, "bm": 100, "bc": 0, "cs": 750}}
        o1b = {rk1: {"x": 400000, "si": 100000, "ss": 250, "sm": 100, "sc": 300, "ai": 0, "ash": 0, "am": 100, "ac": 0, "bi": 0, "bsh": 0, "bm": 100, "bc": 0, "cs": 750}}
        r1a = json.loads(R.render(json.dumps({"handler": tid1, "input": o1a})))
        r1b = json.loads(R.render(json.dumps({"handler": tid1, "input": o1b})))
        self.assertEqual(C.check_runtime(json.dumps(o1a), json.dumps(r1a)), [])
        self.assertEqual(C.check_runtime(json.dumps(o1b), json.dumps(r1b)), [])
        self.assertEqual(r1a["seed_cents"], 174999)
        self.assertEqual(r1b["seed_cents"], 175000)
        self.assertEqual(r1b["seed_participates"], 1)
        o1c = {rk1: {"x": 1000000, "si": 0, "ss": 0, "sm": 100, "sc": 0, "ai": 300000, "ash": 500, "am": 100, "ac": 100, "bi": 600000, "bsh": 100, "bm": 100, "bc": 100, "cs": 400}}
        r1c = json.loads(R.render(json.dumps({"handler": tid1, "input": o1c})))
        self.assertEqual(C.check_runtime(json.dumps(o1c), json.dumps(r1c)), [])
        self.assertEqual(r1c["a_cents"], 300000)
        self.assertEqual(r1c["b_cents"], 600000)

        # 2. Notional pool: zero net pool -> bank_net == 0
        tid2 = "fin-tres-notional-pool-ic-int"
        rk2 = next(k for k, v in R.KEY_TO_TASK.items() if v == tid2)
        o2 = {rk2: {"as_of": "2025-03-31", "b1": 1000000, "b2": -1000000, "b3": 0, "pc": 200, "pd": 800, "ic": 300, "id": 600}}
        r2 = json.loads(R.render(json.dumps({"handler": tid2, "input": o2})))
        self.assertEqual(C.check_runtime(json.dumps(o2), json.dumps(r2)), [])
        self.assertEqual(r2["bank_net"], 0)
        self.assertEqual(r2["treasury_residual"], 30000)

if __name__ == "__main__":
    unittest.main()
