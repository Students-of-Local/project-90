import json
import subprocess
import tempfile
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
SKILL = BASE / "skills" / "cx-crm-retention-suite-a"
RENDER = SKILL / "scripts" / "render.py"
CHECK = SKILL / "scripts" / "check.py"
DEV = SKILL / "evals" / "dev.jsonl"
HELDOUT = SKILL / "evals" / "heldout.jsonl"


def load_jsonl(path: Path):
    lines = [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [json.loads(l) for l in lines]


def run_render(extraction_obj, expect_rc=0):
    p = subprocess.run(
        ["python3", str(RENDER)],
        input=json.dumps(extraction_obj),
        text=True,
        capture_output=True,
        check=False,
    )
    assert p.returncode == expect_rc, (p.returncode, p.stdout, p.stderr)
    out = p.stdout.strip()
    return json.loads(out) if out else None


def run_check(mode, case_obj, output_text):
    with tempfile.TemporaryDirectory() as td:
        case_path = Path(td) / "case.json"
        out_path = Path(td) / "out.json"
        case_path.write_text(json.dumps(case_obj), encoding="utf-8")
        out_path.write_text(output_text, encoding="utf-8")
        p = subprocess.run(
            ["python3", str(CHECK), "--mode", mode, "--case", str(case_path), "--output", str(out_path)],
            text=True,
            capture_output=True,
            check=False,
        )
    return p.returncode, p.stdout.strip(), p.stderr.strip()


def parse_extraction_from_case(case_obj):
    # Parse bullets into extraction object (mirrors the memo format used in evals).
    task_id = case_obj["task_id"]
    inp = case_obj["input"]
    if "(no details provided)" in inp:
        return {"workflow": task_id, "fields": None}
    fields = {}
    for line in inp.splitlines():
        if not line.startswith("- "):
            continue
        key, val = line[2:].split(":", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
            fields[key] = json.loads(val)
        elif val == "true":
            fields[key] = True
        elif val == "false":
            fields[key] = False
        elif val == "null":
            fields[key] = None
        else:
            try:
                fields[key] = int(val)
            except ValueError:
                # fallback for unexpected; should not happen in these evals
                fields[key] = val
    if "(empty submission)" in inp and not fields:
        return {"workflow": task_id, "fields": {}}
    return {"workflow": task_id, "fields": fields}


class TestCxCrmRetentionSuiteA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = load_jsonl(DEV)
        cls.heldout = load_jsonl(HELDOUT) if HELDOUT.is_file() else None

    def test_eval_counts_and_coverage(self):
        self.assertEqual(len(self.dev), 40)
        dev_ids = {c["task_id"] for c in self.dev}
        manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(set(manifest["fulfills"]), dev_ids)
        for wf in manifest["fulfills"]:
            self.assertEqual(sum(1 for c in self.dev if c["task_id"] == wf), 2)
        if self.heldout is None:
            return
        self.assertEqual(len(self.heldout), 40)
        held_ids = {c["task_id"] for c in self.heldout}
        self.assertEqual(set(manifest["fulfills"]), held_ids)
        for wf in manifest["fulfills"]:
            self.assertEqual(sum(1 for c in self.heldout if c["task_id"] == wf), 2)
        # disjoint
        self.assertTrue({c["id"] for c in self.dev}.isdisjoint({c["id"] for c in self.heldout}))
        self.assertTrue({c["input"] for c in self.dev}.isdisjoint({c["input"] for c in self.heldout}))

    def _assert_case_passes(self, case):
        extraction = parse_extraction_from_case(case)
        rendered = run_render(extraction)
        self.assertEqual(rendered, case["expected"])
        # grade on rendered output
        rc, out, err = run_check("grade", case, json.dumps(rendered))
        self.assertEqual(rc, 0, msg=f"grade failed for {case['id']}: {out} {err}")
        self.assertIn("PASS", out)
        # runtime on extraction output
        rc2, out2, err2 = run_check("runtime", case, json.dumps(extraction))
        self.assertEqual(rc2, 0, msg=f"runtime failed for {case['id']}: {out2} {err2}")
        self.assertIn("PASS", out2)
        # grade also accepts extraction object (per check implementation)
        rc3, out3, err3 = run_check("grade", case, json.dumps(extraction))
        self.assertEqual(rc3, 0, msg=f"grade-extraction failed for {case['id']}: {out3} {err3}")

    def test_dev_cases(self):
        for case in self.dev:
            with self.subTest(case=case["id"]):
                self._assert_case_passes(case)

    def test_heldout_cases(self):
        if not HELDOUT.is_file() or self.heldout is None:
            self.skipTest("heldout.jsonl withheld")
        for case in self.heldout:
            with self.subTest(case=case["id"]):
                self._assert_case_passes(case)

    def test_runtime_rejects_bad_workflow(self):
        case = self.dev[0]
        extraction = parse_extraction_from_case(case)
        extraction["workflow"] = "cx-not-real"
        rc, out, _ = run_check("runtime", case, json.dumps(extraction))
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", out)

    def test_runtime_rejects_missing_key(self):
        case = self.dev[0]
        extraction = parse_extraction_from_case(case)
        # remove one key
        key = next(iter(extraction["fields"].keys()))
        del extraction["fields"][key]
        rc, out, _ = run_check("runtime", case, json.dumps(extraction))
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", out)

    def test_runtime_rejects_wrong_type(self):
        case = self.dev[0]
        extraction = parse_extraction_from_case(case)
        # change an int to string
        extraction["fields"]["purchase_day"] = "120"
        rc, out, _ = run_check("runtime", case, json.dumps(extraction))
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", out)

    def test_grade_rejects_tampered_expected(self):
        case = dict(self.dev[0])
        case["expected"] = dict(self.dev[0]["expected"])
        case["expected"]["days_since_purchase"] = 999999
        rendered = self.dev[0]["expected"]  # correct render
        rc, out, _ = run_check("grade", case, json.dumps(rendered))
        self.assertNotEqual(rc, 0)
        self.assertTrue("FAIL:" in out or "FIX:" in out)

    def test_runtime_rejects_malformed_json(self):
        case = self.dev[0]
        rc, out, _ = run_check("runtime", case, "{not json")
        self.assertNotEqual(rc, 0)
        self.assertIn("FIX:", out)

    def test_renderer_invalid_and_missing(self):
        # unknown workflow -> exit 1 but structured error on stdout
        r = run_render({"workflow": "nope", "fields": {}}, expect_rc=1)
        self.assertEqual(r["status"], "invalid")
        # missing fields returns needs_more_data
        r = run_render({"workflow": "cx-quarter-end-skew-audit", "fields": {}})
        self.assertEqual(r["status"], "needs_more_data")
        self.assertIn("missing", r)
        # bad shape
        r = run_render({"workflow": "cx-quarter-end-skew-audit", "fields": []})
        self.assertEqual(r["status"], "invalid")
        self.assertEqual(r["error"], "bad_shape")


if __name__ == "__main__":
    unittest.main()
