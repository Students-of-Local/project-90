"""Unit tests for n90-prop-gov-01 checker and renderer."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "n90-prop-gov-01"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"


def _load(mod_name: str, path: Path):
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHK = _load("n90_prop_gov_01_check", SKILL_DIR / "scripts" / "check.py")
RND = _load("n90_prop_gov_01_render", SKILL_DIR / "scripts" / "render.py")


def _rows(p: Path) -> list[dict]:
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


class TestCheckN90PropGov01(unittest.TestCase):
    def test_dev_roundtrip_passes(self) -> None:
        for row in _rows(DEV):
            wf, fields = CHK._extract_memo(row["input"])
            raw_ext = json.dumps({"workflow": wf, "fields": fields})
            rendered = RND.render_output({"workflow": wf, "fields": fields})
            self.assertEqual(rendered, row["expected"], row["id"])
            self.assertEqual(CHK.check_runtime(row, raw_ext), [], row["id"])
            self.assertEqual(CHK.check_runtime(row, json.dumps(rendered)), [], row["id"])
            self.assertEqual(CHK.check_grade(row, json.dumps(rendered)), [], row["id"])

    def test_heldout_roundtrip_passes(self) -> None:
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl absent")
        for row in _rows(HELDOUT):
            wf, fields = CHK._extract_memo(row["input"])
            rendered = RND.render_output({"workflow": wf, "fields": fields})
            self.assertEqual(rendered, row["expected"], row["id"])
            self.assertEqual(CHK.check_grade(row, json.dumps(rendered)), [], row["id"])

    def test_negative_cases_fail(self) -> None:
        row = _rows(DEV)[0]
        self.assertTrue(CHK.check_runtime(row, ""))
        self.assertTrue(CHK.check_runtime(row, "not-json"))
        self.assertTrue(CHK.check_runtime(row, json.dumps({"workflow": "wrong", "fields": {}})))
        bad = dict(row["expected"])
        bad["total_usd"] = 999999
        self.assertTrue(CHK.check_runtime(row, json.dumps(bad)))
        self.assertTrue(CHK.check_grade(row, json.dumps(bad)))
        self.assertEqual(RND.render_output({"workflow": "gov-ins-builders-risk-hard-soft", "fields": {"budgets": "b1:bad:10", "policy_limit_usd": 100}})["status"], "invalid")
        self.assertEqual(RND.render_output({"workflow": "gov-ins-iso-ppc-hydrant-check", "fields": {"ppc_class": True, "hydrant_ft": 100, "station_miles": 1}})["status"], "invalid")

    def test_cli_modes(self) -> None:
        row = _rows(DEV)[0]
        with tempfile.TemporaryDirectory() as td:
            cp = Path(td) / "case.json"
            op = Path(td) / "out.json"
            cp.write_text(json.dumps(row), encoding="utf-8")
            op.write_text(json.dumps(row["expected"]), encoding="utf-8")
            self.assertEqual(CHK.main(["runtime", "--case", str(cp), "--output", str(op)]), 0)
            self.assertEqual(CHK.main(["grade", "--case", str(cp), "--output", str(op)]), 0)
            op.write_text("{}", encoding="utf-8")
            self.assertEqual(CHK.main(["runtime", "--case", str(cp), "--output", str(op)]), 1)


if __name__ == "__main__":
    unittest.main()
