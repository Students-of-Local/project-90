"""Unit tests for n95-vl-03."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SDIR = ROOT / "skills" / "n95-vl-03"
DEV = SDIR / "evals" / "dev.jsonl"
HELDOUT = SDIR / "evals" / "heldout.jsonl"


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, SDIR / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


_r = _load("n95_vl_03_render_test", "scripts/render.py")
_c = _load("n95_vl_03_check_test", "scripts/check.py")


class TestN95Vl03(unittest.TestCase):
    def test_valid_and_refusal_render(self) -> None:
        p = {"workflow": "ops-vl-receipt-tax-tip-reconcile", "fields": {"sub_c": "$40.00", "tax_c": "$3.20", "tip_c": "$8.00", "total_c": "$51.20"}}
        out = _r.render(p)
        self.assertEqual(out, _c.compute_expected(p))
        self.assertEqual(out["status"], "valid")
        ref = {"workflow": "unreadable-image", "fields": {}}
        self.assertEqual(_r.render(ref), {"task_id": "unreadable-image", "status": "needs_more_data", "reason": "unreadable_image"})
        self.assertEqual(_c.check_runtime({}, json.dumps(ref)), [])
        self.assertEqual(_c.check_runtime({}, json.dumps(_r.render(ref))), [])

    def test_negative_validation(self) -> None:
        self.assertEqual(_r.render({})["status"], "invalid")
        self.assertEqual(_r.render({"workflow": "unreadable-image", "fields": {"x": 1}})["status"], "invalid")
        self.assertEqual(_r.render({"workflow": "ops-vl-w2-box-crosswalk-audit", "fields": {"box3_c": True, "box4_c": 0, "box5_c": 0, "box6_c": 0}})["status"], "invalid")
        self.assertTrue(_c.check_runtime({}, '{"workflow":"unreadable-image","fields":{"a":1}}'))
        self.assertTrue(_c.check_runtime({}, '{"task_id":"unreadable-image","status":"needs_more_data","reason":"wrong"}'))
        self.assertTrue(_c.check_runtime({}, "not-json"))

    def test_assets_disjoint_and_cli(self) -> None:
        dev_rows = [json.loads(ln) for ln in DEV.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(dev_rows), 16)
        dev_h = set()
        for r in dev_rows:
            img = SDIR / r["images"][0]
            self.assertTrue(img.is_file(), r["id"])
            dev_h.add(hashlib.sha256(img.read_bytes()).hexdigest())
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl not present")
        hel_rows = [json.loads(ln) for ln in HELDOUT.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(hel_rows), 16)
        hel_h = {hashlib.sha256((SDIR / r["images"][0]).read_bytes()).hexdigest() for r in hel_rows}
        self.assertFalse(dev_h & hel_h)
        with tempfile.TemporaryDirectory() as td:
            cp = pathlib.Path(td) / "case.json"
            op = pathlib.Path(td) / "out.txt"
            cp.write_text(json.dumps(dev_rows[0]), encoding="utf-8")
            op.write_text(json.dumps(dev_rows[0]["expected"]), encoding="utf-8")
            self.assertEqual(_c.main(["runtime", "--case", str(cp), "--output", str(op)]), 0)
            self.assertEqual(_c.main(["grade", "--case", str(cp), "--output", str(op)]), 0)


if __name__ == "__main__":
    unittest.main()
