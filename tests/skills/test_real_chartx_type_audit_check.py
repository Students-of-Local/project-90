#!/usr/bin/env python3
"""Unit tests for real-chartx-type-audit."""
from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "real-chartx-type-audit"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


render_mod = _load("render_cx", SKILL_DIR / "scripts" / "render.py")
check_mod = _load("check_cx", SKILL_DIR / "scripts" / "check.py")


class TestRealChartXTypeAudit(unittest.TestCase):
    def test_valid_and_refusal(self) -> None:
        r = render_mod.render({"chart_family": "bar_chart"})
        self.assertEqual(r["chart_family"], "bar")
        self.assertEqual(check_mod.check_runtime({}, json.dumps(r)), [])
        ref = render_mod.render({"chart_family": "unreadable"})
        self.assertEqual(ref["status"], "needs_more_data")
        self.assertEqual(check_mod.check_runtime({}, json.dumps(ref)), [])

    def test_failures_caught(self) -> None:
        self.assertTrue(check_mod.check_runtime({}, json.dumps({"chart_family": "invalid_type"})))
        self.assertTrue(check_mod.check_runtime({}, json.dumps({"wrong": "bar"})))
        self.assertTrue(check_mod.check_grade(
            {"expected": {"task_id": "real-chartx-type-audit", "status": "valid", "chart_family": "pie", "recommended_encoding": "part_to_whole_slices"}},
            json.dumps({"chart_family": "bar"}),
        ))

    def test_assets_exist(self) -> None:
        for sp in ("dev", "heldout"):
            for line in (SKILL_DIR / "evals" / f"{sp}.jsonl").read_text().splitlines():
                c = json.loads(line)
                for rel in c["images"]:
                    self.assertTrue((SKILL_DIR / rel).exists(), rel)


if __name__ == "__main__":
    unittest.main()
