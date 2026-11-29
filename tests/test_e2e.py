"""Unit tests for cold-start e2e runner (hash verification, cycling, CLI parsing)."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.catalog_v2 import show_catalog_entry  # noqa: E402
from p90.cli import build_parser  # noqa: E402
from p90.e2e import _select_trials, run_e2e, verify_gguf_hash  # noqa: E402


class TestE2ERunner(unittest.TestCase):
    def test_verify_gguf_hash_refuses_mismatch(self) -> None:
        entry = show_catalog_entry("conventional-commit", ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            fake_gguf = Path(tmp) / "fake.gguf"
            fake_gguf.write_bytes(b"not-a-real-gguf-weight-file")
            with self.assertRaises(ValueError) as ctx:
                verify_gguf_hash(entry, gguf_path=fake_gguf)
            self.assertIn("MISMATCH", str(ctx.exception))

    def test_select_trials_cycles_with_distinct_seeds(self) -> None:
        cases = [{"id": f"c{i}"} for i in range(10)]
        plan = _select_trials(cases, n=100, base_seed=1)
        self.assertEqual(len(plan), 100)
        # Every (case_id, seed) pair must be distinct
        pairs = {(c["id"], s) for c, s in plan}
        self.assertEqual(len(pairs), 100)
        self.assertEqual(sorted({s for _, s in plan}), list(range(1, 11)))

    def test_e2e_cli_parser(self) -> None:
        parser = build_parser()
        args = parser.parse_args(
            ["e2e", "conventional-commit", "--n", "100", "--pipeline", "code_only", "--include-sendback"]
        )
        self.assertEqual(args.cmd, "e2e")
        self.assertEqual(args.entry_id, "conventional-commit")
        self.assertEqual(args.n, 100)
        self.assertEqual(args.pipeline, "code_only")
        self.assertTrue(args.include_sendback)

    def test_code_only_pipeline_runs_end_to_end_with_sendback(self) -> None:
        res, saved = run_e2e(
            "conventional-commit",
            n=10,
            pipeline="code_only",
            include_sendback=True,
            allow_dirty=True,
            verbose=False,
            root=ROOT,
            save=False,
        )
        self.assertIsNone(saved)
        self.assertEqual(res["pipeline"], "code_only")
        self.assertEqual(res["counts"]["send_back_correct"], res["trial_design"]["incomplete_trials"])
        self.assertEqual(res["counts"]["send_back_wrong"], 0)
        self.assertEqual(res["trial_design"]["split_label"], "public held-out (leaked), not sealed")
        self.assertIsNotNone(res["statistics"]["unique_instance_clopper_pearson_upper_95"])
        self.assertIsNotNone(res["statistics"]["per_trial_clopper_pearson_upper_95"])
        # code_only does not falsely claim Ollama's server_args_file
        self.assertIsNone(res["provenance"]["server_args_file"])

    def test_dirty_worktree_refused_unless_allow_dirty(self) -> None:
        from unittest import mock

        with mock.patch("p90.e2e._git_provenance", return_value=("deadbeef", True, ["M foo.py"])):
            with self.assertRaises(RuntimeError) as ctx:
                run_e2e(
                    "conventional-commit",
                    n=1,
                    pipeline="code_only",
                    allow_dirty=False,
                    verbose=False,
                    root=ROOT,
                    save=False,
                )
            self.assertIn("dirty git worktree", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
