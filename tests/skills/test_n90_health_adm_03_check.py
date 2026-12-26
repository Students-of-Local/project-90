#!/usr/bin/env python3
"""Unit tests for n90-health-adm-03 renderer and clean-room checker."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "n90-health-adm-03"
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


chk = _load_mod("n90_health_adm_03_check", CHECK)
rnd = _load_mod("n90_health_adm_03_render", RENDER)


def _run_py(script: Path, args: list[str], stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(script), *args], input=stdin_text, text=True, capture_output=True, check=False)


class TestHealthAdm03(unittest.TestCase):
    def _verify_split(self, cases: list[dict]) -> None:
        with tempfile.TemporaryDirectory() as td:
            tdir = Path(td)
            for c in cases:
                wf, fields = chk._extract_memo(c["input"])
                self.assertIsNotNone(wf, f"unparsed title in {c['id']}")
                r = _run_py(RENDER, [], stdin_text=json.dumps({"workflow": wf, "fields": fields}))
                self.assertEqual(r.returncode, 0, f"render failed on {c['id']}: {r.stdout} {r.stderr}")
                rendered = r.stdout.strip()
                self.assertEqual(json.loads(rendered), c["expected"], f"render mismatch on {c['id']}")
                cf, of = tdir / "case.json", tdir / "out.json"
                cf.write_text(json.dumps(c), encoding="utf-8")
                of.write_text(rendered, encoding="utf-8")
                self.assertEqual(_run_py(CHECK, ["--mode", "runtime", "--case", str(cf), "--output", str(of)]).returncode, 0)
                self.assertEqual(_run_py(CHECK, ["--mode", "grade", "--case", str(cf), "--output", str(of)]).returncode, 0)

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

    def test_negative_cases(self) -> None:
        self.assertTrue(chk.check_runtime("Subject: foo\n", "{bad"))
        self.assertTrue(chk.check_runtime('Subject: Pharmacy free-text/semi-structured Sig to NCPDP structured Sig XML/JSON\n- dose_mg: 250\n', json.dumps({"workflow": "wrong", "fields": {"dose_mg": 250}})))
        self.assertEqual(rnd.render_payload({"workflow": "med-ncpdp-structured-sig-json", "fields": {"dose_mg": True, "per_day": 2}})["status"], "invalid")
        self.assertEqual(chk._compute("med-ncpdp-structured-sig-json", {"dose_mg": True, "per_day": 2})["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
