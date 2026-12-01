"""Frame source pin, population and labeling requests."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90 import frame  # noqa: E402
from tests.test_frame import git, run_cli  # noqa: E402

REAL_FRAME = ROOT / "research" / "frame"


def make_csv(n: int) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["O*NET-SOC Code", "Title", "Task ID", "Task", "Task Type"])
    for i in range(n):
        group = ("11", "15", "43")[i % 3]
        writer.writerow([f"{group}-1011.00", f"Title {group}", str(1000 + i), f"Do task {i}, carefully.", "Core"])
    return buf.getvalue().encode("utf-8")


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        self.close()


class FrameFixture(unittest.TestCase):
    rows = 250

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.data = make_csv(self.rows)
        self.source = {
            "file": "onet/task_statements.csv",
            "sha256": hashlib.sha256(self.data).hexdigest(),
            "statements": self.rows,
            "url": "https://example.invalid/task_statements.csv",
            "version": "test",
        }
        frame.write_json(self.dir / frame.SOURCE_FILE, self.source)
        shutil.copy(REAL_FRAME / frame.RUBRIC_FILE, self.dir / frame.RUBRIC_FILE)
        git(self.dir, "init", "-q", "-b", "main")
        git(self.dir, "add", frame.SOURCE_FILE, frame.RUBRIC_FILE)
        git(self.dir, "commit", "-q", "-m", "frame inputs")

    def place_file(self) -> Path:
        path = self.dir / self.source["file"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.data)
        return path


class TestFetch(FrameFixture):
    def test_download_is_verified_against_the_pin(self) -> None:
        path, how = frame.fetch(self.dir, opener=lambda req, timeout: FakeResponse(self.data))
        self.assertEqual(how, "downloaded")
        self.assertEqual(path.read_bytes(), self.data)

    def test_wrong_download_is_refused_and_not_kept(self) -> None:
        with self.assertRaises(frame.FrameError) as ctx:
            frame.fetch(self.dir, opener=lambda req, timeout: FakeResponse(self.data + b"x"))
        self.assertIn("does not match the pin", str(ctx.exception))
        self.assertEqual(list((self.dir / "onet").iterdir()), [])

    def test_existing_file_is_checked_without_network(self) -> None:
        self.place_file()

        def no_network(req, timeout):
            raise AssertionError("fetch went to the network for a file it already had")

        self.assertEqual(frame.fetch(self.dir, opener=no_network)[1], "verified")
        (self.dir / self.source["file"]).write_bytes(self.data.replace(b"task 1,", b"task 7,"))
        with self.assertRaises(frame.FrameError):
            frame.fetch(self.dir, opener=no_network)

    def test_real_pin_names_onet_31(self) -> None:
        src = frame.read_source(REAL_FRAME)
        self.assertEqual(src["version"], "31.0")
        self.assertTrue(src["url"].startswith("https://www.onetcenter.org/dl_files/database/db_31_0_csv/"))
        self.assertEqual(len(src["sha256"]), 64)


class TestPopulationAndPrompts(FrameFixture):
    def test_population_rows(self) -> None:
        self.place_file()
        rows, _ = frame.load_population(self.dir)
        self.assertEqual(len(rows), self.rows)
        self.assertEqual(rows[1], {"task_id": "1001", "soc": "15-1011.00", "group": "15", "title": "Title 15", "task": "Do task 1, carefully."})

    def test_population_refuses_an_unpinned_file(self) -> None:
        self.place_file().write_bytes(self.data.replace(b"Do task 1,", b"Do task 9,"))
        with self.assertRaises(frame.FrameError):
            frame.load_population(self.dir)

    def test_prompts_carry_the_rubric_verbatim_and_nothing_else(self) -> None:
        self.place_file()
        rubric = frame.rubric_text(self.dir / frame.RUBRIC_FILE)
        self.assertIn("Criterion a: done entirely at a computer.", rubric)
        self.assertTrue(rubric.endswith('why all pass>"}'))
        file_text = (REAL_FRAME / frame.RUBRIC_FILE).read_text(encoding="utf-8")
        self.assertIn(frame.RUBRIC_BEGIN + "\n" + rubric + "\n" + frame.RUBRIC_END, file_text)
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("prompts used the network")):
            rows = frame.build_prompts(self.dir, "haiku")
        self.assertEqual(len(rows), self.rows)
        population = {row["task_id"]: row for row in frame.load_population(self.dir)[0]}
        for row in rows:
            self.assertEqual(row["system"], rubric)
            self.assertEqual((row["temperature"], row["model"]), (0, "claude-haiku-5-5"))
            self.assertEqual(row["user"], frame.statement_text(population[row["task_id"]]))
        out = self.dir / "haiku.prompts.jsonl"
        frame.write_jsonl(out, rows)
        text = out.read_text(encoding="utf-8")
        self.assertIn(json.dumps(rubric, ensure_ascii=False), text)
        self.assertNotIn("heldout", text.lower())
        self.assertNotIn("heldout", Path(frame.__file__).read_text(encoding="utf-8"))

    def test_recheck_is_a_fixed_200(self) -> None:
        self.place_file()
        first = frame.build_prompts(self.dir, "recheck")
        again = frame.build_prompts(self.dir, "recheck")
        self.assertEqual(len(first), frame.RECHECK_SIZE)
        self.assertEqual(first, again)
        self.assertEqual({row["model"] for row in first}, {"claude-sonnet-5-5"})

    def test_recheck_ranks_by_sha256_not_random(self) -> None:
        import hashlib as h

        self.place_file()
        population = frame.load_population(self.dir)[0]
        seed = frame.seed_from_sha256(self.source["sha256"])
        with mock.patch("random.Random", side_effect=AssertionError("the recheck used random")):
            chosen = frame.recheck_ids(population, self.source["sha256"])
        ids = [row["task_id"] for row in population]
        expected = sorted(ids, key=lambda t: (h.sha256(f"{seed}:{t}".encode("ascii")).hexdigest(), int(t)))[:frame.RECHECK_SIZE]
        self.assertEqual(chosen, sorted(expected, key=int))

    def test_prompts_use_only_the_committed_rubric(self) -> None:
        self.place_file()
        path = self.dir / frame.RUBRIC_FILE
        path.write_text(path.read_text(encoding="utf-8").replace("Criterion a:", "Criterion a (edited):"), encoding="utf-8")
        with self.assertRaises(frame.FrameError) as ctx:
            frame.build_prompts(self.dir, "haiku")
        self.assertIn("uncommitted changes", str(ctx.exception))
        with self.assertRaises(SystemExit):
            with mock.patch("sys.stderr", io.StringIO()):
                run_cli("frame", "prompts", "--frame-dir", str(self.dir), "--labeler", "haiku", "--rubric", str(path))

    def test_crlf_checkout_sends_the_committed_lf_rubric(self) -> None:
        self.place_file()
        git(self.dir, "config", "core.autocrlf", "true")
        path = self.dir / frame.RUBRIC_FILE
        path.unlink()
        git(self.dir, "checkout", "--", frame.RUBRIC_FILE)
        self.assertIn(b"\r\n", path.read_bytes())
        self.assertEqual(git(self.dir, "status", "--porcelain", "--", frame.RUBRIC_FILE), "")
        rows = frame.build_prompts(self.dir, "haiku")
        self.assertNotIn("\r", rows[0]["system"])
        self.assertEqual(rows[0]["system"], frame.rubric_text(REAL_FRAME / frame.RUBRIC_FILE))

    def test_rubric_without_markers_is_refused(self) -> None:
        (self.dir / frame.RUBRIC_FILE).write_text("# no block\n", encoding="utf-8")
        with self.assertRaises(frame.FrameError):
            frame.rubric_text(self.dir / frame.RUBRIC_FILE)


if __name__ == "__main__":
    unittest.main()
