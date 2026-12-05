"""Unit tests for scripts/run_tests_parallel.py."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "run_tests_parallel.py"


def _load_runner():
    spec = importlib.util.spec_from_file_location("run_tests_parallel", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ParallelTestRunnerTests(unittest.TestCase):
    def test_partition_distributes_round_robin_and_excludes_matches(self) -> None:
        mod = _load_runner()
        ids = ["a.T.test_1", "a.T.test_2", "a.T.test_3", "b.T.test_skip_me", "c.T.test_4"]
        buckets, excluded = mod.partition_tests(ids, workers=2, excludes=["test_skip_me"])
        self.assertEqual(excluded, ["b.T.test_skip_me"])
        self.assertEqual(buckets, [["a.T.test_1", "a.T.test_3"], ["a.T.test_2", "c.T.test_4"]])

    def test_parallel_runner_passes_and_fails_on_real_temp_suite(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp) / "tests"
            tdir.mkdir()
            (tdir / "__init__.py").write_text("", encoding="utf-8")
            (tdir / "test_ok.py").write_text(
                "import sys, unittest\n"
                "class Ok(unittest.TestCase):\n"
                "    def test_a(self):\n"
                "        sys.stdout.write('no-newline')\n"
                "        self.assertEqual(1 + 1, 2)\n"
                "    def test_b(self): self.assertTrue(True)\n",
                encoding="utf-8",
            )
            ok = subprocess.run(
                [sys.executable, str(SCRIPT), "--start-dir", str(tdir), "--top-level-dir", tmp, "--workers", "2"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertIn("Ran 2 tests across 2 workers", ok.stdout)

            (tdir / "test_bad.py").write_text(
                "import unittest\n"
                "class Bad(unittest.TestCase):\n"
                "    def test_fail(self): self.assertEqual(1, 2)\n",
                encoding="utf-8",
            )
            bad = subprocess.run(
                [sys.executable, str(SCRIPT), "--start-dir", str(tdir), "--top-level-dir", tmp, "--workers", "2"],
                capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
            self.assertIn("failures=1", bad.stdout)


if __name__ == "__main__":
    unittest.main()
