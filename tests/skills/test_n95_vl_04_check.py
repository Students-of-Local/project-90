"""Unit tests for n95-vl-04."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SDIR = ROOT / "skills" / "n95-vl-04"
DEV = SDIR / "evals" / "dev.jsonl"
HELDOUT = SDIR / "evals" / "heldout.jsonl"


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, SDIR / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


_r = _load("n95_vl_04_render_test", "scripts/render.py")
_c = _load("n95_vl_04_check_test", "scripts/check.py")


class TestN95Vl04(unittest.TestCase):
    def test_dev_assets_and_parity(self) -> None:
        rows = [json.loads(ln) for ln in DEV.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(rows), 15)
        for row in rows:
            for rel in row["images"]:
                self.assertTrue((SDIR / rel).is_file(), rel)
            exp = row["expected"]
            self.assertEqual(_c.check_runtime(row, json.dumps(exp)), [], row["id"])
            self.assertEqual(_c.check_grade(row, json.dumps(exp)), [], row["id"])

    def test_heldout_disjoint_assets(self) -> None:
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl not present")
        dev_rows = [json.loads(ln) for ln in DEV.read_text(encoding="utf-8").splitlines() if ln.strip()]
        hel_rows = [json.loads(ln) for ln in HELDOUT.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(hel_rows), 15)
        dh = {hashlib.sha256((SDIR / r["images"][0]).read_bytes()).hexdigest() for r in dev_rows}
        hh = {hashlib.sha256((SDIR / r["images"][0]).read_bytes()).hexdigest() for r in hel_rows}
        self.assertFalse(dh & hh)

    def test_render_check_strict_validation_and_negatives(self) -> None:
        self.assertEqual(_r.render({"workflow": "unreadable-image", "fields": {}})["status"], "needs_more_data")
        self.assertEqual(_r.render({"workflow": "unreadable-image", "fields": {"x": 1}})["status"], "invalid")
        self.assertEqual(_r.render({"workflow": "ops-vl-electrical-meter-kwh-ocr", "fields": {"prev_dial": True, "curr_dial": 1, "usage": 1}})["status"], "invalid")
        self.assertEqual(_r.render({})["status"], "invalid")
        self.assertEqual(_r.render("bad")["status"], "invalid")
        self.assertEqual(_c.compute_out({"workflow": "unreadable-image", "fields": {"x": 1}})["status"], "invalid")
        self.assertTrue(_c.check_runtime({}, "not json"))
        self.assertTrue(_c.check_runtime({}, json.dumps({"task_id": "unreadable-image", "status": "needs_more_data", "reason": "wrong"})))
        self.assertTrue(_c.check_runtime({}, json.dumps({"workflow": "vin-door-sticker-ocr", "fields": {"vin17": "A\u0000B", "front_psi": 32, "rear_psi": 30}})))
        self.assertTrue(_c.check_runtime({}, json.dumps({"workflow": "vin-door-sticker-ocr", "fields": {"vin17": "1HGCM82633A004352", "front_psi": True, "rear_psi": 30}})))
        sample = {"workflow": "ops-vl-handwritten-inventory-ocr", "fields": {"sku": "BIN-1", "counted": 10, "expected": 12}}
        self.assertEqual(_r.render(sample), _c.compute_out(sample))
        with tempfile.TemporaryDirectory() as td:
            cp = pathlib.Path(td) / "case.json"
            op = pathlib.Path(td) / "out.txt"
            cp.write_text(json.dumps({"id": "t", "expected": _r.render(sample)}), encoding="utf-8")
            op.write_text(json.dumps(sample), encoding="utf-8")
            self.assertEqual(_c.main(["runtime", "--case", str(cp), "--output", str(op)]), 0)
            self.assertEqual(_c.main(["grade", "--case", str(cp), "--output", str(op)]), 0)


if __name__ == "__main__":
    unittest.main()
