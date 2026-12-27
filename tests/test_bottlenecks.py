"""Regression tests for honesty batch probing, compact catalog round-trip, and fast search loading."""
from __future__ import annotations

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from p90.catalog import (
    _current_builtin_preprocessor_sha256,
    _current_native_preprocessor_tools,
    compact_catalog_for_disk,
    hydrate_catalog,
    load_fast_catalog,
)
from p90.script_runner import run_checker, run_checker_batch


class CheckerBatchParityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_batch_matches_single_run_checker_across_pass_fail_and_crash(self) -> None:
        scripts = self.root / "scripts"
        scripts.mkdir()
        checker = scripts / "check.py"
        checker.write_text(
            "import argparse, json, sys\n"
            "p = argparse.ArgumentParser()\n"
            "p.add_argument('phase')\n"
            "p.add_argument('--case', required=True)\n"
            "p.add_argument('--output', required=True)\n"
            "a = p.parse_args()\n"
            "c = json.load(open(a.case))\n"
            "o = open(a.output).read().strip()\n"
            "if o == 'BOOM': raise RuntimeError('kaboom')\n"
            "if o == 'EXIT2': sys.exit(2)\n"
            "if a.phase == 'runtime':\n"
            "    if o.startswith('OK:'): sys.exit(0)\n"
            "    print('FIX: bad runtime'); sys.exit(1)\n"
            "if o == c.get('expected'): sys.exit(0)\n"
            "print('FIX: mismatch'); sys.exit(1)\n",
            encoding="utf-8",
        )
        jobs = [
            ("runtime", {"id": "1", "input": "hi", "expected": "OK:1"}, "OK:1", True),
            ("runtime", {"id": "1", "input": "hi", "expected": "OK:1"}, "BAD", True),
            ("grade", {"id": "1", "input": "hi", "expected": "OK:1"}, "OK:1", True),
            ("grade", {"id": "1", "input": "hi", "expected": "OK:1"}, "OK:2", True),
            ("runtime", {"id": "1", "input": "hi", "expected": "OK:1"}, "EXIT2", False),
            ("runtime", {"id": "1", "input": "hi", "expected": "OK:1"}, "BOOM", False),
        ]
        single = [run_checker(checker, ph, pl, cand, include_input=inc) for ph, pl, cand, inc in jobs]
        batched = run_checker_batch(checker, jobs)
        self.assertEqual(len(batched), len(single))
        for s, b in zip(single, batched):
            self.assertEqual(b.passed, s.passed)
            self.assertEqual(b.exit_code, s.exit_code)
            if "kaboom" in s.output:
                self.assertIn("kaboom", b.output)
            else:
                self.assertEqual(b.output, s.output)

    def test_batch_falls_back_when_script_calls_os_exit(self) -> None:
        scripts = self.root / "scripts"
        scripts.mkdir()
        checker = scripts / "check.py"
        checker.write_text("import os\nos._exit(0)\n", encoding="utf-8")
        jobs = [
            ("runtime", {"id": "1", "input": "a"}, "x", False),
            ("runtime", {"id": "2", "input": "b"}, "y", False),
        ]
        res = run_checker_batch(checker, jobs)
        self.assertEqual([(r.passed, r.exit_code) for r in res], [(True, 0), (True, 0)])


class CompactCatalogTests(unittest.TestCase):
    def test_compact_and_hydrate_lossless_round_trip(self) -> None:
        sample = {
            "stats": {"total_tasks": 2},
            "monorepo_skills": [
                {
                    "id": "demo-skill",
                    "skill_path": "skills/demo-skill/SKILL.md",
                    "skill_url": "https://example.com/demo-skill",
                    "security_scanned": True,
                    "tags": ["finance", "csv"],
                    "evidence": {"bare_passed": 0, "distilled_passed": 30},
                    "safety_note": "Monorepo vetted",
                }
            ],
            "skills": [
                {
                    "id": "task-1",
                    "title": "Task One",
                    "domain": "fin",
                    "checker": "exact",
                    "lfm3_head": "LFM3-1.7B",
                    "preferred_script_lang": "rust",
                    "scope": "Task One",
                    "tags": ["csv", "extra", "finance"],
                    "status": "fulfilled",
                    "official": True,
                    "p90_certified": True,
                    "tested": True,
                    "security_scanned": True,
                    "fulfilled_by_skill": "demo-skill",
                    "skill_path": "skills/demo-skill/SKILL.md",
                    "skill_url": "https://example.com/demo-skill",
                    "external_repo": None,
                    "evidence": {"bare_passed": 0, "distilled_passed": 30},
                    "safety_note": "Monorepo vetted",
                },
                {
                    "id": "task-2",
                    "title": "Task Two",
                    "domain": "ops",
                    "checker": "exact",
                    "lfm3_head": "LFM3-1.7B",
                    "preferred_script_lang": "python",
                    "scope": "Custom scope",
                    "tags": ["ops"],
                    "status": "open",
                    "official": True,
                    "p90_certified": False,
                    "tested": False,
                    "security_scanned": False,
                    "fulfilled_by_skill": None,
                    "skill_path": None,
                    "skill_url": None,
                    "external_repo": None,
                    "evidence": None,
                },
            ],
        }
        compact = compact_catalog_for_disk(sample)
        self.assertLess(len(json.dumps(compact)), len(json.dumps(sample)))
        self.assertNotIn("evidence", compact["skills"][0])
        self.assertNotIn("safety_note", compact["skills"][0])
        hydrated = hydrate_catalog(copy.deepcopy(compact))
        self.assertEqual(hydrated, sample)

    def test_load_fast_catalog_uses_fresh_disk_cache_and_rebuilds_when_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "registry").mkdir()
            (root / "registry" / "tasks.json").write_text('{"tasks":[]}', encoding="utf-8")
            (root / "site").mkdir()
            cat_path = root / "site" / "catalog.json"
            cached = {
                "stats": {"total_tasks": 0},
                "monorepo_skills": [],
                "skills": [],
                "builtin_preprocessor_sha256": _current_builtin_preprocessor_sha256(),
                "preprocessor_tools": _current_native_preprocessor_tools(),
            }
            cat_path.write_text(json.dumps(cached), encoding="utf-8")
            future = cat_path.stat().st_mtime + 10
            os.utime(cat_path, (future, future))

            with mock.patch("p90.catalog.build_catalog", side_effect=AssertionError("should not rebuild")):
                self.assertEqual(load_fast_catalog(root)["stats"]["total_tasks"], 0)

            stale = cat_path.stat().st_mtime - 100
            os.utime(cat_path, (stale, stale))
            with mock.patch("p90.catalog.build_catalog", return_value={"stats": {"total_tasks": 99}, "skills": []}) as m:
                self.assertEqual(load_fast_catalog(root)["stats"]["total_tasks"], 99)
                m.assert_called_once()


if __name__ == "__main__":
    unittest.main()
