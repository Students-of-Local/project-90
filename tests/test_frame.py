"""Frame math, freeze and draw: the sample is fixed by the committed frame, not chosen."""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90 import frame  # noqa: E402
from p90.cli import main  # noqa: E402

GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        check=True, capture_output=True, env=GIT_ENV,
    )


def rows_for(sizes: dict[str, int]) -> list[dict]:
    rows, next_id = [], 1
    for group, size in sizes.items():
        for _ in range(size):
            rows.append({"task_id": str(next_id), "group": group, "soc": f"{group}-0000.00", "task": f"task {next_id}"})
            next_id += 1
    return rows


def run_cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class TestFrameMath(unittest.TestCase):
    def test_wilson_matches_hand_checked_value(self) -> None:
        low, high = frame.wilson(1380, 1500)
        self.assertEqual(round(low, 4), 0.9052)  # Decimal at 40 digits: 0.90517369838...
        self.assertEqual(round(high, 4), 0.9327)  # 0.93268057981...

    def test_wilson_all_successes(self) -> None:
        low, high = frame.wilson(1500, 1500)
        self.assertEqual(high, 1.0)
        self.assertLess(low, 1.0)
        self.assertEqual(round(low, 4), 0.9974)

    def test_wilson_rejects_impossible_counts(self) -> None:
        code, _, err = run_cli("frame", "wilson", "--k", "5", "--n", "3")
        self.assertEqual(code, 1)
        self.assertIn("FIX:", err)

    def test_kappa_identical_lists(self) -> None:
        labels = [True, False, True, True, False]
        self.assertEqual(frame.cohen_kappa(labels, list(labels)), 1.0)
        self.assertEqual(frame.cohen_kappa([True] * 4, [True] * 4), 1.0)

    def test_kappa_textbook_two_by_two(self) -> None:
        # 20 yes/yes, 5 yes/no, 10 no/yes, 15 no/no: po 0.70, pe 0.50, kappa 0.40.
        first = [True] * 20 + [True] * 5 + [False] * 10 + [False] * 15
        second = [True] * 20 + [False] * 5 + [True] * 10 + [False] * 15
        self.assertAlmostEqual(frame.cohen_kappa(first, second), 0.4, places=12)

    def test_proportional_allocation_is_exact(self) -> None:
        self.assertEqual(frame.allocate({"11": 500, "13": 300, "15": 200}, 100), {"11": 50, "13": 30, "15": 20})
        sample, quota = frame.draw_sample(rows_for({"11": 500, "13": 300, "15": 200}), 100, seed=7)
        self.assertEqual(quota, {"11": 50, "13": 30, "15": 20})
        self.assertEqual(len(sample), 100)
        self.assertEqual(sum(row["group"] == "13" for row in sample), 30)

    def test_largest_remainders_win(self) -> None:
        # Exact quotas 4.55, 1.75, 0.70: floors give 5, the two largest remainders (13, 15) get the last 2.
        self.assertEqual(frame.allocate({"11": 65, "13": 25, "15": 10}, 7), {"11": 4, "13": 2, "15": 1})
        # Equal remainders: the lower group code wins, and the total is still n.
        self.assertEqual(frame.allocate({"11": 7, "13": 7, "15": 6}, 10), {"11": 4, "13": 3, "15": 3})
        self.assertEqual(sum(frame.allocate({"11": 333, "13": 333, "15": 334}, 750).values()), 750)

    def test_cannot_draw_more_than_the_frame(self) -> None:
        with self.assertRaises(frame.FrameError):
            frame.allocate({"11": 3}, 4)


class TestFreezeAndDraw(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        git(self.repo, "init", "-q")
        self.frame_file = self.repo / frame.FRAME_FILE
        frame.write_jsonl(self.frame_file, rows_for({"11": 60, "13": 25, "43": 15}))
        git(self.repo, "add", frame.FRAME_FILE)
        git(self.repo, "commit", "-q", "-m", "frame")

    def cli(self, *argv: str) -> tuple[int, str, str]:
        return run_cli("frame", *argv[:1], "--frame-dir", str(self.repo), *argv[1:])

    def freeze_and_commit(self) -> None:
        self.assertEqual(self.cli("freeze")[0], 0)
        git(self.repo, "add", frame.LOCK_FILE)
        git(self.repo, "commit", "-q", "-m", "lock")

    def test_draw_before_freeze_is_refused(self) -> None:
        code, out, err = self.cli("draw", "--n", "10")
        self.assertNotEqual(code, 0)
        self.assertEqual(err.strip(), "freeze the frame first")
        self.assertFalse((self.repo / frame.SAMPLE_FILE).exists())

    def test_draw_after_frame_changed_is_refused(self) -> None:
        self.freeze_and_commit()
        with self.frame_file.open("a", encoding="utf-8") as fh:
            fh.write('{"group": "43", "task_id": "999", "task": "late"}\n')
        code, _, err = self.cli("draw", "--n", "10")
        self.assertEqual((code, err.strip()), (1, "freeze the frame first"))

    def test_draw_refuses_a_lock_commit_outside_history(self) -> None:
        self.freeze_and_commit()
        lock = (self.repo / frame.LOCK_FILE).read_text(encoding="utf-8")
        (self.repo / frame.LOCK_FILE).write_text(lock.replace('"commit": "', '"commit": "0'), encoding="utf-8")
        code, _, err = self.cli("draw", "--n", "10")
        self.assertEqual((code, err.strip()), (1, "freeze the frame first"))

    def test_freeze_refuses_uncommitted_changes(self) -> None:
        with self.frame_file.open("a", encoding="utf-8") as fh:
            fh.write("\n")
        code, _, err = self.cli("freeze")
        self.assertEqual(code, 1)
        self.assertIn("uncommitted changes", err)
        self.assertFalse((self.repo / frame.LOCK_FILE).exists())

    def test_same_frame_gives_the_same_sample(self) -> None:
        self.freeze_and_commit()
        self.assertEqual(self.cli("draw", "--n", "20")[0], 0)
        first = (self.repo / frame.SAMPLE_FILE).read_bytes()
        self.assertEqual(self.cli("draw", "--n", "20")[0], 0)
        self.assertEqual((self.repo / frame.SAMPLE_FILE).read_bytes(), first)
        meta = json.loads((self.repo / frame.SAMPLE_META_FILE).read_text(encoding="utf-8"))
        self.assertEqual(meta["per_group"], {"11": 12, "13": 5, "43": 3})
        self.assertEqual(meta["seed"], frame.seed_from_sha256(frame.sha256_file(self.frame_file)))

    def test_one_byte_changes_the_seed(self) -> None:
        sha = frame.sha256_file(self.frame_file)
        data = self.frame_file.read_bytes()
        self.frame_file.write_bytes(data.replace(b"task 1\"", b"task 1 \"", 1))
        self.assertNotEqual(frame.seed_from_sha256(frame.sha256_file(self.frame_file)), frame.seed_from_sha256(sha))
        self.assertLess(frame.seed_from_sha256(sha), 2**63)


if __name__ == "__main__":
    unittest.main()
