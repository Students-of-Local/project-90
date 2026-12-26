#!/usr/bin/env python3
"""Unit tests for hr-people-ops-ext-a renderer and clean-room checker."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "hr-people-ops-ext-a"
RENDER = SKILL_DIR / "scripts" / "render.py"
CHECK = SKILL_DIR / "scripts" / "check.py"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


chk = _load_mod("hr_people_ops_ext_a_check", CHECK)
rnd = _load_mod("hr_people_ops_ext_a_render", RENDER)


def _run_py(script: Path, args: list[str], stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        input=stdin_text,
        text=True,
        capture_output=True,
        check=False,
    )


class TestHrPeopleOpsExtA(unittest.TestCase):
    def _verify_split(self, cases: list[dict]) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            for c in cases:
                wf, fields = chk._extract_memo(c["input"])
                self.assertIsNotNone(wf, f"unparsed title in {c['id']}")
                raw = json.dumps({"workflow": wf, "fields": fields})
                r = _run_py(RENDER, [], stdin_text=raw)
                self.assertEqual(r.returncode, 0, f"render failed on {c['id']}: {r.stdout} {r.stderr}")
                rendered = r.stdout.strip()
                self.assertEqual(json.loads(rendered), c["expected"], f"render mismatch on {c['id']}")
                cf = tdir / "case.json"
                of = tdir / "out.json"
                cf.write_text(json.dumps(c), encoding="utf-8")
                of.write_text(rendered, encoding="utf-8")
                cr = _run_py(CHECK, ["--mode", "runtime", "--case", str(cf), "--output", str(of)])
                self.assertEqual(cr.returncode, 0, f"runtime failed on {c['id']}: {cr.stdout}")
                cg = _run_py(CHECK, ["--mode", "grade", "--case", str(cf), "--output", str(of)])
                self.assertEqual(cg.returncode, 0, f"grade failed on {c['id']}: {cg.stdout}")

    def test_all_dev_cases(self) -> None:
        dev_cases = [json.loads(line) for line in DEV.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(dev_cases), 40)
        self._verify_split(dev_cases)

    def test_heldout_cases(self) -> None:
        if not HELDOUT.is_file():
            self.skipTest("heldout.jsonl not present in checkout")
        ho_cases = [json.loads(line) for line in HELDOUT.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(ho_cases), 40)
        self._verify_split(ho_cases)

    def test_negative_wrong_workflow(self) -> None:
        memo = 'Subject: Plant cumulative OT-offered hours CSV + urgent shift to fair callout\n- workers: "w1:5"\n'
        self.assertTrue(chk.check_runtime(memo, json.dumps({"workflow": "wrong-slug", "fields": {"workers": "w1:5"}})))

    def test_negative_dropped_bullet(self) -> None:
        memo = 'Subject: Per-diem/PRN healthcare worker shifts CSV to monthly minimum-shift QA\n- workers: "p1:2"\n- min_shifts: 3\n'
        self.assertTrue(chk.check_runtime(memo, json.dumps({"workflow": "hr-wfm-prn-perdiem-min-shifts", "fields": {"workers": "p1:2"}})))

    def test_negative_extra_key(self) -> None:
        memo = 'Subject: Plant cumulative OT-offered hours CSV + urgent shift to fair callout\n- workers: "w1:5"\n'
        self.assertTrue(chk.check_runtime(memo, json.dumps({"workflow": "hr-wfm-ot-equalization-wheel", "fields": {"workers": "w1:5", "extra": 1}})))

    def test_negative_bool_not_int(self) -> None:
        self.assertEqual(rnd.render_payload({"workflow": "hr-wfm-prn-perdiem-min-shifts", "fields": {"workers": "p1:2", "min_shifts": True}})["status"], "invalid")
        self.assertEqual(chk._compute("hr-wfm-prn-perdiem-min-shifts", {"workers": "p1:2", "min_shifts": True})["status"], "invalid")

    def test_negative_invalid_status_and_malformed_json(self) -> None:
        self.assertTrue(chk.check_runtime("Subject: foo\n", "{bad"))
        self.assertTrue(chk.check_runtime("Subject: foo\n", json.dumps({"task_id": "hr-wfm-ot-equalization-wheel", "status": "bogus"})))

    def test_leap_year_date_boundary(self) -> None:
        out = rnd.render_payload({
            "workflow": "hr-soc-mandated-reporter-train",
            "fields": {"staff": "a:2024-02-29|b:2024-02-28", "as_of_date": "2024-02-29"},
        })
        self.assertEqual(out["expired_ids"], ["b"])
        out_bad = rnd.render_payload({
            "workflow": "hr-soc-mandated-reporter-train",
            "fields": {"staff": "a:2025-02-29", "as_of_date": "2025-03-01"},
        })
        self.assertEqual(out_bad["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
