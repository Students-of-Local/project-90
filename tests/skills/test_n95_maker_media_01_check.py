"""Unit tests for n95-maker-media-01."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SDIR = ROOT / "skills" / "n95-maker-media-01"
DEV = SDIR / "evals" / "dev.jsonl"
HELDOUT = SDIR / "evals" / "heldout.jsonl"


def _load(mod_name: str, rel: str):
    spec = importlib.util.spec_from_file_location(mod_name, SDIR / rel)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


_r = _load("n95_maker_media_01_render_test", "scripts/render.py")
_c = _load("n95_maker_media_01_check_test", "scripts/check.py")


class TestN95MakerMedia01(unittest.TestCase):
    def test_dev_parity_and_runtime(self) -> None:
        rows = [json.loads(ln) for ln in DEV.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(rows), 8)
        for row in rows:
            wf, bullets = _c.parse_memo_lines(row["input"])
            self.assertIsNotNone(wf)
            ext = json.dumps({"workflow": wf, "fields": bullets}, separators=(",", ":"))
            self.assertEqual(_c.check_runtime(row, ext), [], row["id"])
            self.assertEqual(_c.check_grade(row, ext), [], row["id"])
            self.assertEqual(_r.render({"workflow": wf, "fields": bullets}), row["expected"], row["id"])
            self.assertEqual(_c.compute_expected({"workflow": wf, "fields": bullets}), row["expected"], row["id"])

    def test_heldout_parity(self) -> None:
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl not present")
        rows = [json.loads(ln) for ln in HELDOUT.read_text(encoding="utf-8").splitlines() if ln.strip()]
        self.assertEqual(len(rows), 12)
        for row in rows:
            wf, bullets = _c.parse_memo_lines(row["input"])
            ext = json.dumps({"workflow": wf, "fields": bullets}, separators=(",", ":"))
            self.assertEqual(_c.check_runtime(row, ext), [], row["id"])
            self.assertEqual(_c.check_grade(row, ext), [], row["id"])
            self.assertEqual(_r.render({"workflow": wf, "fields": bullets}), row["expected"], row["id"])
            self.assertEqual(_c.compute_expected({"workflow": wf, "fields": bullets}), row["expected"], row["id"])

    def test_error_branches_and_bare_schema_parity(self) -> None:
        cases = [
            ({"workflow": "parametric-3d-part", "fields": {"shape": "box", "dims_mm": "40|40|40", "wall_mm": 25}}, "invalid_wall"),
            ({"workflow": "parametric-3d-part", "fields": {"shape": "box", "dims_mm": "10|40|40", "wall_mm": 5}}, "wall_exceeds_dim"),
            ({"workflow": "parametric-3d-part", "fields": {"shape": "box", "dims_mm": "40|40|40", "wall_mm": ""}}, "needs_more_data"),
            ({"workflow": "short-documentary", "fields": {"title": "Trail", "clip_secs": "5|5", "fps": 25}}, "invalid_fps"),
            ({"workflow": "unknown", "fields": {}}, "bad_shape"),
            ({"workflow": "parametric-3d-part", "fields": "not-a-dict"}, "bad_shape"),
            ({"workflow": "parametric-3d-part", "fields": {"shape": "box", "dims_mm": "40|40|40", "wall_mm": 2, "extra": 1}}, "bad_input"),
            ("not-a-dict", "bad_shape"),
        ]
        for payload, want in cases:
            r_out = _r.render(payload)
            c_out = _c.compute_expected(payload)
            self.assertEqual(r_out, c_out)
            if want == "needs_more_data":
                self.assertEqual(r_out["status"], "needs_more_data")
            else:
                self.assertEqual(r_out["status"], "invalid")
                self.assertEqual(r_out["error"], want)

        manifest = json.loads((SDIR / "manifest.json").read_text(encoding="utf-8"))
        err_enums = {}
        for branch in manifest["bare_output_schema"]["oneOf"]:
            if branch["properties"]["status"]["enum"] == ["invalid"]:
                wf = branch["properties"]["task_id"]["enum"][0]
                err_enums[wf] = set(branch["properties"]["error"]["enum"])
        for wf in ("parametric-3d-part", "short-documentary"):
            self.assertIn(wf, err_enums)
            for code in ("invalid_dims", "invalid_wall", "wall_exceeds_dim", "invalid_clips", "invalid_fps", "bad_input", "bad_shape", "bad_json"):
                self.assertIn(code, err_enums[wf])
        for row in [json.loads(ln) for ln in DEV.read_text(encoding="utf-8").splitlines() if ln.strip()]:
            if row["expected"].get("status") == "invalid":
                self.assertIn(row["expected"]["error"], err_enums[row["expected"]["task_id"]])

    def test_strict_json_rendered_fix_and_cli_failures(self) -> None:
        row = json.loads(DEV.read_text(encoding="utf-8").splitlines()[0])
        dup = '{"workflow":"parametric-3d-part","fields":{"shape":"box","dims_mm":"80|50|30","wall_mm":999,"wall_mm":3}}'
        nan = '{"workflow":"parametric-3d-part","fields":{"shape":"box","dims_mm":"80|50|30","wall_mm":NaN}}'
        inf = '{"workflow":"parametric-3d-part","fields":{"shape":"box","dims_mm":"80|50|30","wall_mm":Infinity}}'
        self.assertTrue(_c.check_runtime(row, dup))
        self.assertTrue(_c.check_runtime(row, nan))
        self.assertTrue(_c.check_runtime(row, inf))
        dev_rows = [json.loads(ln) for ln in DEV.read_text(encoding="utf-8").splitlines() if ln.strip()]
        neg = next(r for r in dev_rows if r["expected"].get("status") == "invalid")
        bad_ren = json.dumps({"task_id": neg["expected"]["task_id"], "status": "invalid", "error": "bad_input"})
        errs = _c.check_runtime(neg, bad_ren)
        self.assertTrue(errs)
        self.assertNotIn("fields", errs[0])
        self.assertIn("rendered invalid", errs[0])
        with tempfile.TemporaryDirectory() as td:
            cp = pathlib.Path(td) / "case.json"
            op = pathlib.Path(td) / "out.txt"
            ip = pathlib.Path(td) / "in.json"
            cp.write_text(json.dumps(row), encoding="utf-8")
            op.write_text(dup, encoding="utf-8")
            self.assertEqual(_c.main(["runtime", "--case", str(cp), "--output", str(op)]), 1)
            self.assertEqual(_c.main(["grade", "--case", str(cp), "--output", str(op)]), 1)
            ip.write_text(dup, encoding="utf-8")
            self.assertEqual(_r.main(["--input", str(ip)]), 1)
            ip.write_text(nan, encoding="utf-8")
            self.assertEqual(_r.main(["--input", str(ip)]), 1)

    def test_fail_closed_and_cli(self) -> None:
        row = json.loads(DEV.read_text(encoding="utf-8").splitlines()[0])
        wf0, b0 = _c.parse_memo_lines(row["input"])
        self.assertTrue(_c.check_runtime(row, "bad"))
        self.assertTrue(_c.check_runtime(row, json.dumps({"workflow": "wrong", "fields": {}})))
        self.assertTrue(_c.check_runtime({"input": "Subject: Unknown"}, json.dumps({"workflow": wf0, "fields": b0})))
        self.assertTrue(_c.check_runtime(row, json.dumps({"workflow": wf0, "fields": dict(b0, extra_x=1)})))
        with tempfile.TemporaryDirectory() as td:
            cp = pathlib.Path(td) / "case.json"
            op = pathlib.Path(td) / "out.txt"
            cp.write_text(json.dumps(row), encoding="utf-8")
            op.write_text(json.dumps({"workflow": wf0, "fields": b0}), encoding="utf-8")
            self.assertEqual(_c.main(["runtime", "--case", str(cp), "--output", str(op)]), 0)
            self.assertEqual(_c.main(["grade", "--case", str(cp), "--output", str(op)]), 0)


if __name__ == "__main__":
    unittest.main()
