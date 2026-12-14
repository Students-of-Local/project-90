import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "std-lcov-coverage-rollup"
SCRIPTS = SKILL_DIR / "scripts"
EVALS = SKILL_DIR / "evals"
MANIFEST = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location("std_suite01_" + name, SCRIPTS / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RENDER = _load("render")
CHECK = _load("check")


def _load_jsonl(name: str) -> list[dict]:
    return [json.loads(line) for line in (EVALS / name).read_text(encoding="utf-8").splitlines() if line.strip()]


DEV = _load_jsonl("dev.jsonl")
HELDOUT = _load_jsonl("heldout.jsonl")
ALL = DEV + HELDOUT


class TestStdInteropSuite01(unittest.TestCase):
    def test_manifest_and_probes(self):
        self.assertEqual(MANIFEST["id"], "std-lcov-coverage-rollup")
        self.assertEqual(len(MANIFEST["fulfills"]), 10)
        self.assertEqual(tuple(MANIFEST["fulfills"]), RENDER.TASK_IDS)
        probes = MANIFEST["honesty_probe_inputs"]
        self.assertEqual(len(probes), 2)
        out0 = json.loads(RENDER.render(probes[0]))
        out1 = json.loads(RENDER.render(probes[1]))
        self.assertNotEqual(out0, out1)

    def test_splits_disjoint_and_zero_four_line_proxies(self):
        self.assertGreaterEqual(len(DEV), 20)
        self.assertEqual(len(HELDOUT), 30)
        self.assertFalse({c["input"] for c in DEV} & {c["input"] for c in HELDOUT})
        for tid in RENDER.TASK_IDS:
            self.assertGreaterEqual(sum(1 for c in DEV if c["task_id"] == tid), 2)
            self.assertEqual(sum(1 for c in HELDOUT if c["task_id"] == tid), 3)
        for c in ALL:
            self.assertFalse(c["input"].startswith("Task:"))

    def test_all_50_cases_cli_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for case in ALL:
                with self.subTest(case=case["id"]):
                    envelope = f"TASK: {case['task_id']}\nBEGIN_DOC\n{case['input']}\nEND_DOC\n"
                    in_p = work / "in.txt"
                    out_p = work / "out.json"
                    case_p = work / "case.json"
                    in_p.write_text(envelope, encoding="utf-8")
                    case_p.write_text(json.dumps(case), encoding="utf-8")
                    r = subprocess.run([sys.executable, str(SCRIPTS / "render.py"), "--input", str(in_p)], capture_output=True, text=True, timeout=30)
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    out_p.write_text(r.stdout, encoding="utf-8")
                    self.assertEqual(json.loads(r.stdout), case["expected"])
                    for mode_args in (["runtime"], ["--mode", "runtime"], ["grade"], ["--mode", "grade"]):
                        chk = subprocess.run([sys.executable, str(SCRIPTS / "check.py"), *mode_args, "--case", str(case_p), "--output", str(out_p)], capture_output=True, text=True, timeout=30)
                        self.assertEqual(chk.returncode, 0, chk.stdout + chk.stderr)
                        self.assertEqual(chk.stdout.strip(), "PASS")

    def test_misroute_emits_recovery_fix(self):
        case = DEV[0]
        bad_env = f"TASK: std-logfmt-kv-parse\nBEGIN_DOC\n{case['input']}\nEND_DOC\n"
        with self.assertRaises(RENDER.CardError) as ctx:
            RENDER.render(bad_env)
        self.assertIn("std-lcov-coverage-rollup", str(ctx.exception))

    def test_runtime_rejects_tampered_outputs(self):
        for case in DEV:
            tampered = copy.deepcopy(case["expected"])
            tampered["status"] = "tampered_status"
            self.assertTrue(CHECK.check_runtime(case["input"], json.dumps(tampered)))


if __name__ == "__main__":
    unittest.main()
