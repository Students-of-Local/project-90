#!/usr/bin/env python3
"""Unit tests for hr-people-ops-admin-suite-a renderer and clean-room checker."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "hr-people-ops-admin-suite-a"
RENDER = SKILL_DIR / "scripts" / "render.py"
CHECK = SKILL_DIR / "scripts" / "check.py"
DEV = SKILL_DIR / "evals" / "dev.jsonl"
HELDOUT = SKILL_DIR / "evals" / "heldout.jsonl"

import importlib.util
def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
chk = _load_mod('hr_people_ops_admin_suite_a_check', CHECK)
rnd = _load_mod('hr_people_ops_admin_suite_a_render', RENDER)


def _run_py(script: Path, args: list[str], stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        input=stdin_text,
        text=True,
        capture_output=True,
        check=False,
    )


class TestHrPeopleOpsAdminSuiteA(unittest.TestCase):
    def _verify_split(self, cases: list[dict]) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            for c in cases:
                wf, fields = chk._read_memo(c["input"])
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
        memo = 'Subject: Raw ATS application source & referrer notes to canonical channel CSV\n- apps: "a1:ref"\n'
        self.assertTrue(chk.check_runtime(memo, json.dumps({"workflow": "wrong-slug", "fields": {"apps": "a1:ref"}})))

    def test_negative_dropped_bullet(self) -> None:
        memo = 'Subject: Dec 31 employee PTO balances + policy caps CSV to Jan 1 rollover CSV\n- balances: "e1:10"\n- cap_hrs: 8\n'
        self.assertTrue(chk.check_runtime(memo, json.dumps({"workflow": "hr-pto-carryover-yearend-sweep", "fields": {"balances": "e1:10"}})))

    def test_negative_extra_key(self) -> None:
        memo = 'Subject: Raw ATS application source & referrer notes to canonical channel CSV\n- apps: "a1:ref"\n'
        self.assertTrue(chk.check_runtime(memo, json.dumps({"workflow": "hr-resume-referral-source-norm", "fields": {"apps": "a1:ref", "extra": 1}})))

    def test_negative_bool_not_int(self) -> None:
        self.assertEqual(rnd.render_payload({"workflow": "hr-pto-carryover-yearend-sweep", "fields": {"balances": "e1:10", "cap_hrs": True}})["status"], "invalid")
        self.assertEqual(chk._eval_wf("hr-pto-carryover-yearend-sweep", {"balances": "e1:10", "cap_hrs": True})["status"], "invalid")

    def test_negative_invalid_status_and_malformed_json(self) -> None:
        self.assertTrue(chk.check_runtime("Subject: foo\n", "{bad"))
        self.assertTrue(chk.check_runtime("Subject: foo\n", json.dumps({"task_id": "hr-resume-referral-source-norm", "status": "bogus"})))

    def test_leap_year_date_boundary(self) -> None:
        out = rnd.render_payload({
            "workflow": "hr-comp-signon-vs-merit-elig",
            "fields": {"hires": "a:2024-02-29|b:2024-03-01", "cutoff_date": "2024-02-29"},
        })
        self.assertEqual(out["eligible_ids"], ["a"])
        out_bad = rnd.render_payload({
            "workflow": "hr-comp-signon-vs-merit-elig",
            "fields": {"hires": "a:2025-02-29", "cutoff_date": "2025-02-28"},
        })
        self.assertEqual(out_bad["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
