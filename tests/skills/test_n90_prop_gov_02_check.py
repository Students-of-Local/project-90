#!/usr/bin/env python3
"""Unit tests for n90-prop-gov-02 renderer and clean-room checker."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "n90-prop-gov-02"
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


chk = _load_mod("n90_prop_gov_02_check", CHECK)
rnd = _load_mod("n90_prop_gov_02_render", RENDER)


def _run_py(script: Path, args: list[str], stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        input=stdin_text,
        text=True,
        capture_output=True,
        check=False,
    )


class TestN90PropGov02(unittest.TestCase):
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
        memo = 'Subject: Study-abroad European ECTS transcript CSV to US semester-hour & grade mapping\n- ects_credits: 6\n'
        self.assertTrue(chk.check_runtime(memo, json.dumps({"workflow": "wrong-slug", "fields": {"ects_credits": 6}})))

    def test_negative_dropped_bullet(self) -> None:
        memo = 'Subject: Class field-trip / clinical roster CSV to signed-waiver & emergency-contact QA\n- roster_count: 25\n- signed_count: 24\n'
        self.assertTrue(chk.check_runtime(memo, json.dumps({"workflow": "gov-edu-fieldtrip-permission-chk", "fields": {"roster_count": 25}})))

    def test_negative_extra_key(self) -> None:
        memo = 'Subject: Study-abroad European ECTS transcript CSV to US semester-hour & grade mapping\n- ects_credits: 6\n'
        self.assertTrue(chk.check_runtime(memo, json.dumps({"workflow": "gov-edu-ects-us-credit-convert", "fields": {"ects_credits": 6, "x": 1}})))

    def test_negative_bool_not_int(self) -> None:
        self.assertEqual(rnd.render_payload({"workflow": "gov-edu-ects-us-credit-convert", "fields": {"ects_credits": True}})["status"], "invalid")
        self.assertEqual(chk._compute("gov-edu-ects-us-credit-convert", {"ects_credits": True})["status"], "invalid")

    def test_negative_unicode_ctrl(self) -> None:
        self.assertEqual(rnd.render_payload({"workflow": "gov-edu-isbn13-oer-booklist-qa", "fields": {"isbn13": "9780306406157\u200b"}})["status"], "invalid")
        self.assertEqual(chk._compute("gov-edu-isbn13-oer-booklist-qa", {"isbn13": "9780306406157\x00"})["status"], "invalid")

    def test_negative_invalid_status_and_malformed_json(self) -> None:
        self.assertTrue(chk.check_runtime("Subject: foo\n", "{bad"))
        self.assertTrue(chk.check_runtime("Subject: foo\n", json.dumps({"task_id": "gov-edu-ects-us-credit-convert", "status": "bogus"})))


if __name__ == "__main__":
    unittest.main()
