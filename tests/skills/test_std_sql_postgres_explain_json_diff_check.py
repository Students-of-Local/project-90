import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "std-sql-postgres-explain-json-diff"
RENDER = SKILL_DIR / "scripts" / "render.py"
CHECK = SKILL_DIR / "scripts" / "check.py"


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, check=False)


class TestSuite19SqlEngineeringStandards(unittest.TestCase):
    def _load(self, name: str) -> list[dict]:
        return [json.loads(ln) for ln in (SKILL_DIR / "evals" / name).read_text(encoding="utf-8").splitlines() if ln.strip()]

    def test_all_cases_cli_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            for split in ("dev.jsonl", "heldout.jsonl"):
                for case in self._load(split):
                    env_file = tdp / f"{case['id']}.env"
                    env_file.write_text(f"TASK: {case['task_id']}\nBEGIN_DOC\n{case['input']}\nEND_DOC\n", encoding="utf-8")
                    r = _run([sys.executable, str(RENDER), "--input", str(env_file)])
                    self.assertEqual(r.returncode, 0, f"{case['id']}: {r.stdout} {r.stderr}")
                    out_file = tdp / f"{case['id']}.out"
                    out_file.write_text(r.stdout, encoding="utf-8")
                    case_file = tdp / f"{case['id']}.case.json"
                    case_file.write_text(json.dumps(case), encoding="utf-8")
                    for mode in ("runtime", "grade"):
                        c = _run([sys.executable, str(CHECK), mode, "--case", str(case_file), "--output", str(out_file)])
                        self.assertEqual(c.returncode, 0, f"{case['id']} {mode}: {c.stdout}")

    def test_sqlite_strict_ddl_executes_in_sqlite3(self) -> None:
        for split in ("dev.jsonl", "heldout.jsonl"):
            for case in self._load(split):
                if case["task_id"] == "std-sql-sqlite-strict-table-ddl" and case["expected"]["status"] == "valid":
                    con = sqlite3.connect(":memory:")
                    try:
                        con.execute("PRAGMA foreign_keys = OFF;")
                        con.execute(case["expected"]["strict_ddl"])
                    finally:
                        con.close()

    def test_runtime_rejects_tampering_and_bad_envelopes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            case = self._load("dev.jsonl")[0]
            cf = tdp / "c.json"
            cf.write_text(json.dumps(case), encoding="utf-8")
            bad = dict(case["expected"])
            bad["total_time_ms_delta"] = 9999.0
            of = tdp / "bad.json"
            of.write_text(json.dumps(bad), encoding="utf-8")
            c = _run([sys.executable, str(CHECK), "runtime", "--case", str(cf), "--output", str(of)])
            self.assertNotEqual(c.returncode, 0)
            for raw_bad in (
                case["input"],
                f"TASK: {case['task_id']}\nBEGIN_DOC\n{case['input']}\nEND_DOC\nEND_DOC\n",
                f"TASK: std-sql-null-three-valued-audit\nBEGIN_DOC\n{case['input']}\nEND_DOC\n",
            ):
                ef = tdp / "bad.env"
                ef.write_text(raw_bad, encoding="utf-8")
                r = _run([sys.executable, str(RENDER), "--input", str(ef)])
                self.assertNotEqual(r.returncode, 0)

    def test_splits_disjoint_and_manifest_complete(self) -> None:
        mf = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(mf["fulfills"]), 16)
        dev = self._load("dev.jsonl")
        held = self._load("heldout.jsonl")
        dev_in = {c["input"].strip() for c in dev}
        held_in = {c["input"].strip() for c in held}
        self.assertEqual(len(dev_in), len(dev))
        self.assertEqual(len(held_in), len(held))
        self.assertTrue(dev_in.isdisjoint(held_in))
        self.assertEqual({c["task_id"] for c in dev}, set(mf["fulfills"]))
        self.assertEqual({c["task_id"] for c in held}, set(mf["fulfills"]))


if __name__ == "__main__":
    unittest.main()
