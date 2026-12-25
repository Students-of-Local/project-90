import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "ops-omni-voice-notes-suite"
RENDER = SKILL / "scripts" / "render.py"
CHECK = SKILL / "scripts" / "check.py"
DEV = SKILL / "evals" / "dev.jsonl"
HELD = SKILL / "evals" / "heldout.jsonl"


def run(cmd, inp=None):
    p = subprocess.run(cmd, input=inp, text=True, capture_output=True)
    return p.returncode, p.stdout, p.stderr


def load_jsonl(path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def extraction_json(case):
    # parse the memo bullets to produce the model extraction JSON expected by render.py
    lines = case["input"].replace("\r\n", "\n").split("\n")
    fields = {}
    for line in lines:
        if not line.startswith("- "):
            continue
        body = line[2:]
        idx = body.find(": ")
        if idx < 0:
            continue
        key = body[:idx]
        val = body[idx + 2:]
        # parse JSON literal
        try:
            fields[key] = json.loads(val)
        except Exception:
            fields[key] = val
    return json.dumps({"workflow": case["task_id"], "fields": fields}, separators=(",", ":"), ensure_ascii=False)


class TestOpsOmniVoiceNotesSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = load_jsonl(DEV)
        cls.held = load_jsonl(HELD) if HELD.exists() else []

    def test_eval_counts(self):
        self.assertEqual(len(self.dev), 40)
        dev_ids = {r["id"] for r in self.dev}
        self.assertEqual(len(dev_ids), 40)
        if not HELD.exists():
            self.skipTest("evals/heldout.jsonl withheld from git")
        self.assertEqual(len(self.held), 40)
        held_ids = {r["id"] for r in self.held}
        self.assertEqual(len(held_ids), 40)
        self.assertTrue(dev_ids.isdisjoint(held_ids))
        dev_inputs = {r["input"] for r in self.dev}
        held_inputs = {r["input"] for r in self.held}
        self.assertTrue(dev_inputs.isdisjoint(held_inputs))

    def _check_case(self, case):
        ext = extraction_json(case)
        # render
        rc, out, err = run([sys.executable, str(RENDER)], inp=ext)
        self.assertEqual(rc, 0, msg=f"render failed for {case['id']}: {err}\n{out}")
        got = json.loads(out.strip())
        self.assertEqual(got, case["expected"], msg=f"render mismatch for {case['id']}")

        # grade check
        import tempfile, os
        with tempfile.TemporaryDirectory() as td:
            case_path = Path(td) / "case.json"
            out_path = Path(td) / "out.json"
            case_path.write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")
            out_path.write_text(ext, encoding="utf-8")
            rc, sout, serr = run([sys.executable, str(CHECK), "--mode", "grade", "--case", str(case_path), "--output", str(out_path)])
            self.assertEqual(rc, 0, msg=f"grade failed for {case['id']}: {sout}\n{serr}")
            self.assertIn("PASS", sout)
            # runtime check
            rc, sout, serr = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_path), "--output", str(out_path)])
            self.assertEqual(rc, 0, msg=f"runtime failed for {case['id']}: {sout}\n{serr}")
            self.assertIn("PASS", sout)

    def test_dev_cases(self):
        for case in self.dev:
            self._check_case(case)

    def test_heldout_cases(self):
        for case in self.held:
            self._check_case(case)

    def test_runtime_rejects_bad_workflow(self):
        case = self.dev[0]
        bad = json.dumps({"workflow": "wrong-workflow", "fields": {}}, separators=(",", ":"))
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            case_path = Path(td) / "case.json"
            out_path = Path(td) / "out.json"
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(bad, encoding="utf-8")
            rc, sout, _ = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_path), "--output", str(out_path)])
            self.assertNotEqual(rc, 0)
            self.assertIn("FIX:", sout)

    def test_runtime_rejects_missing_key(self):
        case = self.dev[0]
        ext = json.loads(extraction_json(case))
        # remove one key
        k = next(iter(ext["fields"].keys()))
        del ext["fields"][k]
        bad = json.dumps(ext, separators=(",", ":"), ensure_ascii=False)
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            case_path = Path(td) / "case.json"
            out_path = Path(td) / "out.json"
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(bad, encoding="utf-8")
            rc, sout, _ = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_path), "--output", str(out_path)])
            self.assertNotEqual(rc, 0)
            self.assertIn("FIX:", sout)

    def test_runtime_rejects_wrong_type(self):
        case = self.dev[0]
        ext = json.loads(extraction_json(case))
        # change a string value to int
        for k, v in ext["fields"].items():
            if isinstance(v, str):
                ext["fields"][k] = 12345
                break
        bad = json.dumps(ext, separators=(",", ":"), ensure_ascii=False)
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            case_path = Path(td) / "case.json"
            out_path = Path(td) / "out.json"
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(bad, encoding="utf-8")
            rc, sout, _ = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_path), "--output", str(out_path)])
            self.assertNotEqual(rc, 0)
            self.assertIn("FIX:", sout)

    def test_grade_rejects_tampered_expected(self):
        case = json.loads(json.dumps(self.dev[0]))
        case["expected"]["status"] = "invalid" if case["expected"]["status"] != "invalid" else "valid"
        ext = extraction_json(self.dev[0])
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            case_path = Path(td) / "case.json"
            out_path = Path(td) / "out.json"
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(ext, encoding="utf-8")
            rc, sout, _ = run([sys.executable, str(CHECK), "--mode", "grade", "--case", str(case_path), "--output", str(out_path)])
            self.assertNotEqual(rc, 0)
            self.assertIn("FIX:", sout)

    def test_runtime_rejects_malformed_json(self):
        case = self.dev[0]
        bad = "{not json"
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            case_path = Path(td) / "case.json"
            out_path = Path(td) / "out.json"
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(bad, encoding="utf-8")
            rc, sout, _ = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_path), "--output", str(out_path)])
            self.assertNotEqual(rc, 0)
            self.assertIn("FIX:", sout)


if __name__ == "__main__":
    unittest.main()
