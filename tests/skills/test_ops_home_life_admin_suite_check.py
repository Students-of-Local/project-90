"""Unit tests for ops-home-life-admin-suite."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "skills" / "ops-home-life-admin-suite"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R = _load("r_ops_home", SKILL_DIR / "scripts" / "render.py")
C = _load("c_ops_home", SKILL_DIR / "scripts" / "check.py")


class TestOpsHomeLifeAdminSuite(unittest.TestCase):
    def _rows(self, name: str):
        path = SKILL_DIR / "evals" / name
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def _render_env(self, workflow: str, fields):
        p = subprocess.run(
            [sys.executable, str(SKILL_DIR / "scripts" / "render.py")],
            input=json.dumps({"workflow": workflow, "fields": fields}, separators=(",", ":")),
            text=True,
            capture_output=True,
            check=True,
        )
        return p.stdout.strip()

    def _check_split(self, name: str) -> None:
        rows = self._rows(name)
        self.assertEqual(len(rows), 40, msg=name)
        for row in rows:
            self.assertNotIn(row["task_id"], row["input"], msg=row["id"])
            wf, fields = C._parse_memo(row["input"])
            self.assertEqual(wf, row["task_id"], msg=row["id"])
            out = self._render_env(wf, fields)
            self.assertEqual(out, json.dumps(row["expected"], separators=(",", ":"), sort_keys=True), msg=row["id"])
            extraction = json.dumps({"workflow": wf, "fields": fields}, separators=(",", ":"))
            self.assertEqual(C._runtime_check(row, extraction), [], msg=row["id"])
            self.assertEqual(C._grade_check(row, out), [], msg=row["id"])
            self.assertEqual(C._grade_check(row, extraction), [], msg=row["id"])

    def test_all_dev_cases(self) -> None:
        self._check_split("dev.jsonl")

    def test_heldout_cases(self) -> None:
        if not (SKILL_DIR / "evals" / "heldout.jsonl").is_file():
            self.skipTest("heldout.jsonl withheld")
        self._check_split("heldout.jsonl")

    def test_date_ordinal_and_boundaries(self) -> None:
        import datetime
        for d in [(1970, 1, 1), (2024, 2, 29), (2024, 3, 1), (2025, 12, 31), (2026, 1, 1), (2026, 1, 10), (2027, 6, 15)]:
            self.assertEqual(R._ord_to_date(R._date_to_ord(d)), d)
            self.assertEqual(C._ord_to_dateval(C._date_ord(d)), d)
            self.assertEqual(R._date_to_ord(d), C._date_ord(d))
            self.assertEqual(R._date_to_ord(d) + 719163, datetime.date(*d).toordinal())
        self.assertEqual(R._date_to_ord((2026, 1, 1)) - R._date_to_ord((2025, 12, 31)), 1)
        self.assertEqual(R._date_to_ord((2024, 3, 1)) - R._date_to_ord((2024, 2, 29)), 1)

    def test_allergen_word_boundary_and_honesty_probes(self) -> None:
        row = next(r for r in self._rows("dev.jsonl") if r["id"] == "dev-029")
        self.assertIn("Stir Fry", row["expected"]["unsafe_recipes"])
        manifest = json.loads((SKILL_DIR / "manifest.json").read_text(encoding="utf-8"))
        for probe in manifest["verification"]["honesty_probes"]:
            wf, fields = C._parse_memo(probe["input"])
            self.assertIsNotNone(wf, msg=probe["name"])
            self.assertNotIn(fields, ("__BAD_BULLET__", "__BAD_VALUE__", "__DUP_KEY__"), msg=probe["name"])

    def test_negative_runtime_rejects_bad_extractions(self) -> None:
        rows = self._rows("dev.jsonl")
        row = next(r for r in rows if r["id"] == "dev-001")
        wf, fields = C._parse_memo(row["input"])
        # bad workflow
        bad_wf = json.dumps({"workflow": "ops-home-utility-kwh-trend-audits", "fields": fields}, separators=(",", ":"))
        self.assertTrue(C._runtime_check(row, bad_wf))
        # missing key
        missing = dict(fields)
        del missing["account"]
        bad_missing = json.dumps({"workflow": wf, "fields": missing}, separators=(",", ":"))
        self.assertTrue(C._runtime_check(row, bad_missing))
        # wrong type
        wrong_type = dict(fields)
        wrong_type["prev_kwh"] = "1240"
        bad_type = json.dumps({"workflow": wf, "fields": wrong_type}, separators=(",", ":"))
        self.assertTrue(C._runtime_check(row, bad_type))
        # malformed json
        self.assertTrue(C._runtime_check(row, "{not json"))

    def test_negative_grade_rejects_tampered_expected(self) -> None:
        row = next(r for r in self._rows("dev.jsonl") if r["id"] == "dev-001")
        wf, fields = C._parse_memo(row["input"])
        good = self._render_env(wf, fields)
        good_obj = json.loads(good)
        good_obj["status"] = "invalid"
        tampered = json.dumps(good_obj, separators=(",", ":"), sort_keys=True)
        self.assertTrue(C._grade_check(row, tampered))

    def test_cli_entrypoints(self) -> None:
        row = next(r for r in self._rows("dev.jsonl") if r["id"] == "dev-001")
        wf, fields = C._parse_memo(row["input"])
        extraction = json.dumps({"workflow": wf, "fields": fields}, separators=(",", ":"))
        rendered = self._render_env(wf, fields)
        with tempfile.TemporaryDirectory() as td:
            case_path = Path(td) / "case.json"
            out_path = Path(td) / "out.json"
            case_path.write_text(json.dumps(row), encoding="utf-8")
            # runtime
            out_path.write_text(extraction, encoding="utf-8")
            p = subprocess.run(
                [sys.executable, str(SKILL_DIR / "scripts" / "check.py"), "--mode", "runtime", "--case", str(case_path), "--output", str(out_path)],
                text=True, capture_output=True,
            )
            self.assertEqual(p.returncode, 0, msg=p.stdout + p.stderr)
            self.assertIn("PASS", p.stdout)
            # grade
            out_path.write_text(rendered, encoding="utf-8")
            p = subprocess.run(
                [sys.executable, str(SKILL_DIR / "scripts" / "check.py"), "grade", "--case", str(case_path), "--output", str(out_path)],
                text=True, capture_output=True,
            )
            self.assertEqual(p.returncode, 0, msg=p.stdout + p.stderr)
            self.assertIn("PASS", p.stdout)


if __name__ == "__main__":
    unittest.main()
