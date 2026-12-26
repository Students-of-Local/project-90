import tempfile
import os
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "ops-office-comms-ext-d"
RENDER = SKILL / "scripts" / "render.py"
CHECK = SKILL / "scripts" / "check.py"
DEV = SKILL / "evals" / "dev.jsonl"
HELDOUT = SKILL / "evals" / "heldout.jsonl"


def load_jsonl(path: Path):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def run(cmd, *, input_text=None):
    return subprocess.run(cmd, input=input_text, text=True, capture_output=True)


class TestOpsOfficeCommsExtD(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = load_jsonl(DEV)
        cls.heldout = load_jsonl(HELDOUT) if HELDOUT.is_file() else None

    def test_eval_counts(self):
        self.assertEqual(len(self.dev), 40)
        dev_ids = {r["id"] for r in self.dev}
        self.assertEqual(len(dev_ids), 40)
        if self.heldout is None:
            return
        self.assertEqual(len(self.heldout), 40)
        held_ids = {r["id"] for r in self.heldout}
        self.assertEqual(len(held_ids), 40)
        self.assertTrue(dev_ids.isdisjoint(held_ids))
        dev_inputs = {r["input"] for r in self.dev}
        held_inputs = {r["input"] for r in self.heldout}
        self.assertTrue(dev_inputs.isdisjoint(held_inputs))

    def _grade_case(self, case):
        # build extraction JSON from memo
        # parse bullets ourselves to construct extraction
        title = None
        fields = {}
        for line in case["input"].replace("\r\n", "\n").split("\n"):
            s = line.strip()
            if not s:
                continue
            low = s.lower()
            for prefix in ("subject:", "ticket:", "memo -", "work request:", "example intake:"):
                if low.startswith(prefix):
                    val = s[len(prefix):].strip()
                    if val.startswith(":"):
                        val = val[1:].strip()
                    title = val
                    break
            if title is not None:
                # don't break; we still need bullets
                pass
            if line.startswith("- "):
                body = line[2:]
                if ": " in body:
                    k, v = body.split(": ", 1)
                    # parse type
                    if v == "true":
                        pv = True
                    elif v == "false":
                        pv = False
                    else:
                        try:
                            if "." in v:
                                # could be decimal string number; detect
                                float(v)
                                # keep as number if it looks numeric
                                # but be careful not to convert ids
                                # only convert if entire string is a number
                                pv = json.loads(v)
                            else:
                                pv = json.loads(v)
                        except Exception:
                            pv = v
                    fields[k] = pv
        # map title
        # import check module with unique name to avoid sys.modules["check"] collisions
        _spec = importlib.util.spec_from_file_location("ops_office_comms_ext_d_check", CHECK)
        assert _spec is not None and _spec.loader is not None
        check_mod = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(check_mod)
        wf = check_mod.TITLE_TO_WF.get(title, "")
        extraction = {"workflow": wf, "fields": fields}
        ext_text = json.dumps(extraction, separators=(",", ":"), ensure_ascii=False)

        # runtime on extraction
        case_path = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_case.json"
        out_path = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_out.json"
        try:
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(ext_text, encoding="utf-8")
            r = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_path), "--output", str(out_path)])
            self.assertEqual(r.returncode, 0, msg=f"runtime failed {case['id']}: {r.stdout}\n{r.stderr}")

            # render extraction -> rendered
            r2 = run([sys.executable, str(RENDER)], input_text=ext_text)
            self.assertEqual(r2.returncode, 0, msg=f"render failed {case['id']}: {r2.stderr}")
            rendered = r2.stdout.strip()
            # grade on rendered
            out_path.write_text(rendered, encoding="utf-8")
            r3 = run([sys.executable, str(CHECK), "--mode", "grade", "--case", str(case_path), "--output", str(out_path)])
            self.assertEqual(r3.returncode, 0, msg=f"grade failed {case['id']}: {r3.stdout}\n{r3.stderr}")
            # also grade on extraction
            out_path.write_text(ext_text, encoding="utf-8")
            r4 = run([sys.executable, str(CHECK), "--mode", "grade", "--case", str(case_path), "--output", str(out_path)])
            self.assertEqual(r4.returncode, 0, msg=f"grade-extraction failed {case['id']}: {r4.stdout}\n{r4.stderr}")
        finally:
            if case_path.exists():
                case_path.unlink()
            if out_path.exists():
                out_path.unlink()

    def test_dev_cases(self):
        for case in self.dev:
            self._grade_case(case)

    def test_heldout_cases(self):
        if not HELDOUT.is_file() or self.heldout is None:
            self.skipTest("heldout.jsonl withheld")
        for case in self.heldout:
            self._grade_case(case)

    def test_negative_bad_workflow(self):
        case = self.dev[0]
        bad = json.dumps({"workflow": "wrong-id", "fields": {}}, separators=(",", ":"))
        case_path = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_case.json"
        out_path = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_out.json"
        try:
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(bad, encoding="utf-8")
            r = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_path), "--output", str(out_path)])
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("FAIL", r.stdout)
        finally:
            case_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_negative_missing_key_runtime(self):
        # remove a required bullet from extraction
        case = self.dev[0]  # transit valid
        extraction = {"workflow": "ops-web-transit-gtfs-stop-audit", "fields": {"route_id": "R10", "trip_count": 4}}
        case_path = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_case.json"
        out_path = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_out.json"
        try:
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(json.dumps(extraction), encoding="utf-8")
            r = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_path), "--output", str(out_path)])
            self.assertNotEqual(r.returncode, 0, msg=r.stdout)
        finally:
            case_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_negative_wrong_type(self):
        case = self.dev[0]
        extraction = {"workflow": "ops-web-transit-gtfs-stop-audit", "fields": {"route_id": "R10", "stop_rows": "S1:1:40.700000:-73.900000|S2:2:40.710000:-73.910000|S3:3:40.720000:-73.920000", "trip_count": "4"}}
        case_path = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_case.json"
        out_path = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_out.json"
        try:
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(json.dumps(extraction), encoding="utf-8")
            r = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_path), "--output", str(out_path)])
            self.assertNotEqual(r.returncode, 0)
        finally:
            case_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_negative_tampered_expected(self):
        case = dict(self.dev[0])
        case["expected"] = dict(case["expected"])
        case["expected"]["trip_count"] = 999
        # provide correct rendered output
        extraction = {"workflow": "ops-web-transit-gtfs-stop-audit", "fields": {"route_id": "R10", "stop_rows": "S1:1:40.700000:-73.900000|S2:2:40.710000:-73.910000|S3:3:40.720000:-73.920000", "trip_count": 4}}
        rendered = run([sys.executable, str(RENDER)], input_text=json.dumps(extraction)).stdout.strip()
        case_path = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_case.json"
        out_path = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_out.json"
        try:
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text(rendered, encoding="utf-8")
            r = run([sys.executable, str(CHECK), "--mode", "grade", "--case", str(case_path), "--output", str(out_path)])
            self.assertNotEqual(r.returncode, 0)
        finally:
            case_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)

    def test_negative_malformed_json(self):
        case = self.dev[0]
        case_path = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_case.json"
        out_path = Path(tempfile.gettempdir()) / f"p90_{os.getpid()}_.tmp_out.json"
        try:
            case_path.write_text(json.dumps(case), encoding="utf-8")
            out_path.write_text("{not json", encoding="utf-8")
            r = run([sys.executable, str(CHECK), "--mode", "runtime", "--case", str(case_path), "--output", str(out_path)])
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("FAIL", r.stdout)
        finally:
            case_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
