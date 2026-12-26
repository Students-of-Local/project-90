import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "n91-cx-crm-04"
DEV = SKILL / "evals" / "dev.jsonl"
HELDOUT = SKILL / "evals" / "heldout.jsonl"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHK = _load("n91_cx_crm_04_check", SKILL / "scripts" / "check.py")
RND = _load("n91_cx_crm_04_render", SKILL / "scripts" / "render.py")


class TestN91CxCrm04(unittest.TestCase):
    def test_dev_split_roundtrip(self):
        rows = [json.loads(ln) for ln in DEV.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(rows), 40)
        for row in rows:
            self.assertEqual(CHK.check_grade(row, json.dumps(row["expected"])), [], row["id"])

    def test_heldout_split_roundtrip(self):
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl absent")
        rows = [json.loads(ln) for ln in HELDOUT.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(rows), 40)
        for row in rows:
            self.assertEqual(CHK.check_grade(row, json.dumps(row["expected"])), [], row["id"])

    def test_fail_closed_and_strict_types(self):
        self.assertTrue(CHK.check_runtime("Subject: Unknown\n", json.dumps({"workflow": "unknown", "fields": {}})))
        self.assertTrue(CHK.check_runtime("Subject: Unknown\n", json.dumps({"task_id": "unknown", "status": "valid"})))
        self.assertFalse(CHK._eq_strict(True, 1))
        self.assertEqual(RND.render_payload({"workflow": "cx-flag-cleanup-pr-diff-qa", "fields": {"flag_refs": True}})["status"], "invalid")

    def test_cli_tempfile(self):
        row = json.loads(DEV.read_text(encoding="utf-8").splitlines()[0])
        with tempfile.TemporaryDirectory() as td:
            cp = Path(td) / "case.json"
            op = Path(td) / "out.json"
            cp.write_text(json.dumps(row), encoding="utf-8")
            op.write_text(json.dumps(row["expected"]), encoding="utf-8")
            self.assertEqual(CHK.main(["--mode", "grade", "--case", str(cp), "--output", str(op)]), 0)


if __name__ == "__main__":
    unittest.main()
