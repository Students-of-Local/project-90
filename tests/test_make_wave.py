"""tools/make_wave.py: single-task family files from the frozen sample, in RUBRIC item 8e rank order."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90.factory.family import load_family  # noqa: E402

TOOL = ROOT / "tools" / "make_wave.py"
FRAME_SHA = "ab" * 32
# Under this seed the item 8e rank order is neither group order nor the old sha256(frame_sha256:task_id) order.
SEED_SHA = "ef" * 32
SEED = int(SEED_SHA, 16) % 2**63
PILOT_TASK_IDS = {"1952", "2058", "22611", "23240", "2497", "2570", "15902", "20303"}
ROWS = [
    {"group": "43", "soc": "43-3031.00", "task": "Compute financial fees, interest, and service charges.",
     "task_id": "101", "title": "Bookkeeping Clerks"},
    {"group": "11", "soc": "11-2022.00", "task": "Review operational records and reports to project sales.",
     "task_id": "102", "title": "Sales Managers"},
    {"group": "13", "soc": "13-2011.00", "task": "Prepare tax returns for individuals and small businesses.",
     "task_id": "103", "title": "Accountants and Auditors"},
    {"group": "15", "soc": "15-1252.00", "task": "Modify existing software to correct errors and improve speed.",
     "task_id": "104", "title": "Software Developers"},
    {"group": "29", "soc": "29-1141.00", "task": "Record patients' medical information and vital signs daily.",
     "task_id": "105", "title": "Registered Nurses"},
]


def hash_order(rows: list[dict]) -> list[int]:
    """1-based sample_no values in RUBRIC item 8e rank order across all groups, computed independently."""
    keyed = [(hashlib.sha256(f"{SEED}:{row['task_id']}".encode("ascii")).hexdigest(), int(row["task_id"]), n)
             for n, row in enumerate(rows, start=1)]
    return [n for _, _, n in sorted(keyed)]


def quiet_main(make_wave, args: list[str]) -> int:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return make_wave.main(args)


def tool_module():
    sys.path.insert(0, str(ROOT / "tools"))
    import make_wave
    return make_wave


def run(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), "--root", str(root), *args],
                          capture_output=True, text=True, check=False)


def plan_ids(stdout: str) -> list[str]:
    return [line.split("\t")[0] for line in stdout.splitlines()]


class MakeWaveTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.write_fixture(ROWS)
        self.families = self.root / "factory" / "families"
        self.families.mkdir(parents=True)

    def write_fixture(self, rows: list[dict], seed: int = SEED) -> None:
        frame = self.root / "research" / "frame"
        frame.mkdir(parents=True, exist_ok=True)
        (frame / "sample.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        meta = {"frame_sha256": FRAME_SHA, "seed_sha256": SEED_SHA, "seed": seed}
        (frame / "sample.meta.json").write_text(json.dumps(meta), encoding="utf-8")

    def family_files(self) -> list[str]:
        return sorted(path.name for path in self.families.glob("*.json"))

    def test_1_plan_lists_lowest_hash_rows(self) -> None:
        result = run(self.root, "--count", "2")
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = [f"s{n:04d}" for n in hash_order(ROWS)[:2]]
        self.assertEqual(plan_ids(result.stdout), expected)
        self.assertEqual(expected, ["s0005", "s0003"], "fixture order must differ from group order")
        first = result.stdout.splitlines()[0].split("\t")
        row = ROWS[int(first[1]) - 1]
        self.assertEqual(first[2:4], [row["group"], row["task_id"]])
        self.assertEqual(self.family_files(), [])

    def test_2_task_in_a_family_file_is_skipped(self) -> None:
        order = hash_order(ROWS)
        taken = ROWS[order[0] - 1]
        pilot = {"id": "pilot", "title": "Pilot", "domain": "billing", "notes": "",
                 "tasks": [{"sample_no": order[0], "onet_soc": taken["soc"], "task_id": taken["task_id"],
                            "statement": taken["task"]}]}
        (self.families / "pilot.json").write_text(json.dumps(pilot, indent=2) + "\n", encoding="utf-8")
        result = run(self.root, "--count", "2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(plan_ids(result.stdout), [f"s{n:04d}" for n in order[1:3]])

    def test_3_write_makes_loadable_files(self) -> None:
        result = run(self.root, "--count", "2", "--write", "--wave", "3")
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = [f"s{n:04d}" for n in hash_order(ROWS)[:2]]
        self.assertEqual(self.family_files(), sorted(f"{fid}.json" for fid in expected))
        for family_id in expected:
            family = load_family(self.root, family_id)
            sample_no = int(family_id[1:])
            row = ROWS[sample_no - 1]
            self.assertEqual(family["id"], family_id)
            self.assertEqual(family["title"], f"{row['title']}: {row['task']}")
            self.assertEqual(family["tasks"], [{"sample_no": sample_no, "onet_soc": row["soc"],
                                                "task_id": row["task_id"], "statement": row["task"]}])
            self.assertEqual(family["notes"], f"Wave 3, single-task family made by tools/make_wave.py "
                                              f"from research/frame/sample.jsonl line {sample_no}. "
                                              f"Order: RUBRIC item 8e rank.")
            text = (self.families / f"{family_id}.json").read_text(encoding="utf-8")
            self.assertEqual(text, json.dumps(family, indent=2) + "\n")

    def test_3b_domain_is_the_exact_title_for_its_group(self) -> None:
        result = run(self.root, "--count", "5", "--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        exact = {"43": "Office and Administrative Support Occupations", "11": "Management Occupations",
                 "13": "Business and Financial Operations Occupations", "15": "Computer and Mathematical Occupations",
                 "29": "Healthcare Practitioners and Technical Occupations"}
        for sample_no, row in enumerate(ROWS, start=1):
            self.assertEqual(load_family(self.root, f"s{sample_no:04d}")["domain"], exact[row["group"]], row["group"])

    def test_4_long_title_cut_at_a_word(self) -> None:
        statement = ("Reconciles monthly vendor statements against purchase orders, receiving logs, and invoices, "
                     "then flag every discrepancy for the controller to review before payment.")
        rows = [{**ROWS[0], "task": statement}]
        self.write_fixture(rows)
        result = run(self.root, "--count", "1", "--write")
        self.assertEqual(result.returncode, 0, result.stderr)
        title = load_family(self.root, "s0001")["title"]
        full = f"{ROWS[0]['title']}: {statement}"
        self.assertGreater(len(full), 120)
        self.assertLessEqual(len(title), 120)
        self.assertTrue(full.startswith(title))
        self.assertEqual(full[len(title)], " ", "the cut must fall between words")
        self.assertFalse(title.endswith((" ", ",", ".", "...")))
        self.assertEqual(title.split()[-1], "then")

    def test_4b_cut_drops_a_dangling_separator(self) -> None:
        make_wave = tool_module()
        text = "Clerks: " + "word " * 21 + "fees, interest and charges"
        self.assertEqual(make_wave.cut_title(text, 120), ("Clerks: " + "word " * 21 + "fees").rstrip())
        self.assertEqual(make_wave.cut_title("short title", 120), "short title")
        self.assertEqual(make_wave.cut_title("x" * 130, 120), "x" * 120)

    def test_4c_cut_drops_trailing_stopwords_until_none_remain(self) -> None:
        make_wave = tool_module()
        base = "Clerks: " + "word " * 19 + "records"
        # The 120-char cut lands on "records, and the"; both stopwords and the comma go.
        text = base + ", and the ledger entries for each account"
        self.assertEqual(len(base + ", and the"), 119)
        self.assertEqual(make_wave.cut_title(text, 120), base)
        # Stopword checks are case-blind and only follow a cut.
        self.assertEqual(make_wave.cut_title(base + "; Of The ledgers ledgers", len(base) + 8), base)
        self.assertEqual(make_wave.cut_title("Clerks: post to the", 120), "Clerks: post to the")

    def test_5_unknown_group_exits_2(self) -> None:
        self.write_fixture([{**row, "group": "99"} for row in ROWS])
        for args in (("--count", "2", "--write"), ("--count", "2")):
            result = run(self.root, *args)
            self.assertEqual(result.returncode, 2, result.stdout)
            self.assertIn("unknown SOC major group", result.stderr)
            self.assertEqual(self.family_files(), [])

    def test_6_existing_target_exits_2(self) -> None:
        order = hash_order(ROWS)
        blocker = self.families / f"s{order[1]:04d}.json"
        blocker.write_text('{"id": "x", "tasks": []}\n', encoding="utf-8")
        result = run(self.root, "--count", "2", "--write")
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("already exists", result.stderr)
        self.assertEqual(self.family_files(), [blocker.name])
        self.assertEqual(blocker.read_text(encoding="utf-8"), '{"id": "x", "tasks": []}\n')

    def test_6b_failed_write_removes_files_this_run_made(self) -> None:
        make_wave = tool_module()
        real_open = open
        calls = []

        def failing_open(path, mode="r", *args, **kwargs):
            calls.append(Path(path).name)
            if len(calls) == 2:
                raise OSError(28, "No space left on device")
            return real_open(path, mode, *args, **kwargs)

        with mock.patch.object(make_wave, "open", failing_open, create=True):
            code = quiet_main(make_wave, ["--root", str(self.root), "--count", "3", "--write"])
        self.assertEqual(code, 2)
        self.assertEqual(len(calls), 2)
        self.assertEqual(self.family_files(), [])

    def test_6c_write_opens_new_files_only(self) -> None:
        make_wave = tool_module()
        modes = []
        real_open = open

        def recording_open(path, mode="r", *args, **kwargs):
            modes.append(mode)
            return real_open(path, mode, *args, **kwargs)

        with mock.patch.object(make_wave, "open", recording_open, create=True):
            self.assertEqual(quiet_main(make_wave, ["--root", str(self.root), "--count", "2", "--write"]), 0)
        self.assertEqual(modes, ["x", "x"])

    def test_6d_file_appearing_mid_run_keeps_it_and_removes_ours(self) -> None:
        make_wave = tool_module()
        order = hash_order(ROWS)
        late = self.families / f"s{order[1]:04d}.json"
        real_open = open

        def racing_open(path, mode="r", *args, **kwargs):
            if Path(path) == late:
                late.write_text("someone else\n", encoding="utf-8")
            return real_open(path, mode, *args, **kwargs)

        with mock.patch.object(make_wave, "open", racing_open, create=True):
            self.assertEqual(quiet_main(make_wave, ["--root", str(self.root), "--count", "2", "--write"]), 2)
        self.assertEqual(self.family_files(), [late.name])
        self.assertEqual(late.read_text(encoding="utf-8"), "someone else\n")

    def test_7_plan_is_reproducible(self) -> None:
        first = run(self.root, "--count", "5")
        second = run(self.root, "--count", "5")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout, second.stdout)
        self.assertEqual(len(first.stdout.splitlines()), 5)

    def test_rank_ties_break_by_numeric_task_id(self) -> None:
        make_wave = tool_module()
        key = make_wave.order_key(SEED, {"task_id": "105", "sample_no": 9})
        self.assertEqual(key, (hashlib.sha256(f"{SEED}:105".encode("ascii")).hexdigest(), 105))
        with mock.patch.object(make_wave.hashlib, "sha256") as flat:
            flat.return_value.hexdigest.return_value = "0" * 64
            rows = [{"task_id": tid, "sample_no": n} for n, tid in enumerate(["20", "100", "3"], start=1)]
            ranked = sorted(rows, key=lambda row: make_wave.order_key(SEED, row))
        self.assertEqual([row["task_id"] for row in ranked], ["3", "20", "100"])

    def test_seed_that_disagrees_with_seed_sha256_exits_2(self) -> None:
        self.write_fixture(ROWS, seed=SEED + 1)
        result = run(self.root, "--count", "2")
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("disagrees", result.stderr)
        self.write_fixture(ROWS)
        meta = self.root / "research" / "frame" / "sample.meta.json"
        meta.write_text(json.dumps({"frame_sha256": FRAME_SHA, "seed": SEED}), encoding="utf-8")
        self.assertEqual(run(self.root, "--count", "2").returncode, 2)

    def test_task_with_a_spent_attempt_is_skipped(self) -> None:
        order = hash_order(ROWS)
        attempts = self.root / "research" / "frame" / "attempts"
        attempts.mkdir()
        start = {"event": "start", "skill": "some-skill", "task_ids": [ROWS[order[0] - 1]["task_id"], "999"],
                 "attempt": 1, "utc": "2026-12-01T00:00:00Z"}
        (attempts / "some-skill.jsonl").write_text(json.dumps(start) + "\n\n", encoding="utf-8")
        (self.root / "research" / "frame" / "attempts.jsonl").write_text(
            json.dumps({"event": "start", "task_ids": [ROWS[order[1] - 1]["task_id"]]}) + "\n", encoding="utf-8")
        result = run(self.root, "--count", "2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(plan_ids(result.stdout), [f"s{n:04d}" for n in order[2:4]])

    def test_unreadable_attempt_log_exits_2(self) -> None:
        attempts = self.root / "research" / "frame" / "attempts"
        attempts.mkdir()
        (attempts / "bad.jsonl").write_text("{not json\n", encoding="utf-8")
        result = run(self.root, "--count", "2")
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("attempts/bad.jsonl line 1", result.stderr)

    def test_count_must_be_1_to_200(self) -> None:
        for bad in ("0", "201", "-1", "two"):
            result = run(self.root, "--count", bad)
            self.assertEqual(result.returncode, 2, bad)
        self.assertEqual(run(self.root, "--count", "200").returncode, 0)
        self.assertEqual(self.family_files(), [])


class RealRepoPlanTest(unittest.TestCase):
    def test_8_real_sample_count_20(self) -> None:
        before = sorted(path.name for path in (ROOT / "factory" / "families").glob("*.json"))
        result = subprocess.run([sys.executable, str(TOOL), "--count", "20"],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(len(lines), 20)
        task_ids = {line.split("\t")[3] for line in lines}
        self.assertEqual(len(task_ids), 20)
        self.assertFalse(task_ids & PILOT_TASK_IDS)
        after = sorted(path.name for path in (ROOT / "factory" / "families").glob("*.json"))
        self.assertEqual(before, after, "a plan run must write nothing")

    def test_every_sample_group_has_a_title(self) -> None:
        make_wave = tool_module()
        groups = {json.loads(line)["group"]
                  for line in (ROOT / "research" / "frame" / "sample.jsonl").read_text(encoding="utf-8").splitlines()}
        self.assertTrue(groups <= set(make_wave.SOC_MAJOR_GROUPS))
        self.assertEqual(len(make_wave.SOC_MAJOR_GROUPS), 22)


if __name__ == "__main__":
    unittest.main()
