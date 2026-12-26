import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "prop-ins-edu-gov-suite-a"
RENDER = SKILL_DIR / "scripts" / "render.py"
CHECK = SKILL_DIR / "scripts" / "check.py"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"


def _run(cmd, input_text=None):
    proc = subprocess.run(cmd, input=input_text, text=True, capture_output=True)
    return proc.returncode, proc.stdout, proc.stderr


def _load_jsonl(path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def _extraction_json(case):
    # Build extraction JSON from the case by parsing memo bullets in a minimal way:
    # we trust the case expected task_id and reconstruct fields by running render in reverse? not possible.
    # Instead, derive from the input by using the same extraction convention as render expects:
    # parse bullets. We'll do it here simply.
    from typing import Any

    def parse_scalar(token: str) -> Any:
        if token == "null":
            return None
        if token == "true":
            return True
        if token == "false":
            return False
        if token.startswith('"'):
            return json.loads(token)
        if token.startswith("[") or token.startswith("{"):
            return json.loads(token)
        if token.lstrip("-").isdigit():
            return int(token)
        raise ValueError(token)

    fields = {}
    for line in case["input"].splitlines():
        if line.startswith("- "):
            body = line[2:]
            idx = body.find(": ")
            key = body[:idx]
            val = body[idx + 2:]
            fields[key] = parse_scalar(val)
    return json.dumps({"workflow": case["task_id"], "fields": fields}, separators=(",", ":"))


class PropInsEduGovSuiteATest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev_cases = _load_jsonl(DEV)
        cls.heldout_cases = _load_jsonl(HELDOUT) if HELDOUT.is_file() else None

    def test_eval_counts(self):
        self.assertEqual(len(self.dev_cases), 40)
        dev_ids = {c["id"] for c in self.dev_cases}
        self.assertEqual(len(dev_ids), 40)
        if self.heldout_cases is None:
            return
        self.assertEqual(len(self.heldout_cases), 40)
        held_ids = {c["id"] for c in self.heldout_cases}
        self.assertEqual(len(held_ids), 40)
        self.assertTrue(dev_ids.isdisjoint(held_ids))
        dev_inputs = {c["input"] for c in self.dev_cases}
        held_inputs = {c["input"] for c in self.heldout_cases}
        self.assertTrue(dev_inputs.isdisjoint(held_inputs))

    def _assert_case(self, case):
        extraction = _extraction_json(case)
        rc, out, err = _run([sys.executable, str(RENDER)], input_text=extraction)
        self.assertEqual(rc, 0, msg=f"render failed for {case['id']}: {err}\n{out}")
        rendered = json.loads(out.strip())
        self.assertEqual(rendered, case["expected"], msg=f"render mismatch for {case['id']}")

        with tempfile.TemporaryDirectory() as td:
            case_path = Path(td) / "case.json"
            out_path = Path(td) / "out.json"
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(extraction, encoding="utf-8")
            rc, out_txt, err_txt = _run([
                sys.executable, str(CHECK), "--mode", "runtime",
                "--case", str(case_path), "--output", str(out_path),
            ])
            self.assertEqual(rc, 0, msg=f"runtime check failed for {case['id']}: {out_txt}\n{err_txt}")
            self.assertIn("PASS", out_txt)

            # grade mode on extraction JSON
            rc, out_txt, err_txt = _run([
                sys.executable, str(CHECK), "--mode", "grade",
                "--case", str(case_path), "--output", str(out_path),
            ])
            self.assertEqual(rc, 0, msg=f"grade check failed for {case['id']}: {out_txt}\n{err_txt}")
            self.assertIn("PASS", out_txt)

            # grade mode also accepts already-rendered output
            out_path.write_text(json.dumps(case["expected"], separators=(",", ":"), sort_keys=True), encoding="utf-8")
            rc, out_txt, err_txt = _run([
                sys.executable, str(CHECK), "--mode", "grade",
                "--case", str(case_path), "--output", str(out_path),
            ])
            self.assertEqual(rc, 0, msg=f"grade-on-rendered failed for {case['id']}: {out_txt}\n{err_txt}")

    def test_dev_cases(self):
        for case in self.dev_cases:
            self._assert_case(case)

    def test_heldout_cases(self):
        if not HELDOUT.is_file() or self.heldout_cases is None:
            self.skipTest("heldout.jsonl withheld")
        for case in self.heldout_cases:
            self._assert_case(case)

    def _grade(self, case, output_text):
        with tempfile.TemporaryDirectory() as td:
            case_path = Path(td) / "case.json"
            out_path = Path(td) / "out.json"
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(output_text, encoding="utf-8")
            return _run([sys.executable, str(CHECK), "--mode", "grade", "--case", str(case_path), "--output", str(out_path)])

    def test_negative_bad_workflow(self):
        case = self.dev_cases[0]
        bad = json.dumps({"workflow": "gov-re-unit-turn-budget-variance-WRONG", "fields": {}}, separators=(",", ":"))
        rc, out, _ = self._grade(case, bad)
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", out)

    def test_negative_missing_key(self):
        case = self.dev_cases[0]  # valid turn case
        # drop a key
        extraction = json.loads(_extraction_json(case))
        del extraction["fields"]["unit_id"]
        rc, out, _ = self._grade(case, json.dumps(extraction, separators=(",", ":"), sort_keys=True))
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", out)

    def test_negative_wrong_type(self):
        case = self.dev_cases[0]
        extraction = json.loads(_extraction_json(case))
        extraction["fields"]["budget_cents"] = "125000"  # should be int
        rc, out, _ = self._grade(case, json.dumps(extraction, separators=(",", ":"), sort_keys=True))
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", out)

    def test_negative_tampered_expected_value(self):
        case = self.dev_cases[0]
        tampered = dict(case["expected"])
        tampered["total_cents"] = 999999
        rc, out, _ = self._grade(case, json.dumps(tampered, separators=(",", ":"), sort_keys=True))
        self.assertNotEqual(rc, 0)
        self.assertTrue("FAIL:" in out or "FIX:" in out)

    def test_negative_malformed_json(self):
        case = self.dev_cases[0]
        rc, out, _ = self._grade(case, "{not json")
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", out)

    def test_negative_extra_key_runtime(self):
        case = self.dev_cases[0]
        extraction = json.loads(_extraction_json(case))
        extraction["fields"]["extra"] = "boom"
        rc, out, _ = self._grade(case, json.dumps(extraction, separators=(",", ":"), sort_keys=True))
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", out)


if __name__ == "__main__":
    unittest.main()
