"""Frame math, freeze and draw: the sample is fixed by the published lock and a later beacon, not chosen."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p90 import frame  # noqa: E402

FETCH_JSON = frame.fetch_json  # the real relay reader, kept before any test patches it
from p90.cli import main  # noqa: E402

GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        check=True, capture_output=True, env=GIT_ENV, text=True,
    ).stdout.strip()


def rows_for(sizes: dict[str, int]) -> list[dict]:
    rows, next_id = [], 1
    for group, size in sizes.items():
        for _ in range(size):
            rows.append({"task_id": str(next_id), "group": group, "soc": f"{group}-0000.00", "task": f"task {next_id}"})
            next_id += 1
    return rows


MERGED_AT = "2026-12-01T00:00:00Z"
MERGED_TS = 1796083200


class FakeNet:
    """Stands in for GitHub, the drand relays and the clock, so no test touches the network."""

    def __init__(self, signature: str = "ab" * 48) -> None:
        self.pulls = [{"number": 7, "merged_at": MERGED_AT, "base": {"ref": "main"}}]
        self.signature = signature
        self.overrides: dict[str, dict | None] = {}
        self.now = MERGED_TS + 3600.0
        self.urls: list[str] = []

    @property
    def randomness(self) -> str:
        return hashlib.sha256(bytes.fromhex(self.signature)).hexdigest()

    def github_pulls(self, frame_dir: Path, commit: str) -> list[dict]:
        return self.pulls

    def fetch_json(self, url: str) -> dict | None:
        self.urls.append(url)
        if url in self.overrides:
            return self.overrides[url]
        r = int(url.rsplit("/", 1)[1])
        return {"round": r, "randomness": self.randomness, "signature": self.signature}

    def install(self, case: unittest.TestCase) -> "FakeNet":
        for name, value in (("github_pulls", self.github_pulls), ("fetch_json", self.fetch_json),
                            ("utc_now", lambda: self.now)):
            patcher = mock.patch.object(frame, name, value)
            patcher.start()
            case.addCleanup(patcher.stop)
        guard = mock.patch("urllib.request.urlopen", side_effect=AssertionError("a test reached the network"))
        guard.start()
        case.addCleanup(guard.stop)
        return self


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

    def test_kappa_is_undefined_for_one_shared_class(self) -> None:
        # Chance agreement is 1, so kappa is 0/0: undefined, not perfect agreement.
        self.assertIsNone(frame.cohen_kappa([True] * 4, [True] * 4))
        self.assertIsNone(frame.cohen_kappa([False] * 3, [False] * 3))
        self.assertEqual(frame.cohen_kappa([True] * 4, [False] * 4), 0.0)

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

    def test_small_frame_is_used_whole(self) -> None:
        rows = rows_for({"11": 700, "13": 500, "43": 300})
        sample, quota = frame.draw_sample(rows, 1500, seed=7)
        self.assertEqual((len(sample), quota), (1500, {"11": 700, "13": 500, "43": 300}))
        sample, quota = frame.draw_sample(rows[:1400], 1500, seed=7)
        self.assertEqual({row["task_id"] for row in sample}, {row["task_id"] for row in rows[:1400]})

    def test_draw_ranks_by_sha256_of_seed_and_task_id(self) -> None:
        import hashlib

        rows = rows_for({"11": 60, "13": 25, "43": 15})
        with mock.patch("random.Random", side_effect=AssertionError("the draw used random")):
            sample, quota = frame.draw_sample(rows, 20, seed=42)
        for group, k in quota.items():
            members = [row["task_id"] for row in rows if row["group"] == group]
            expected = sorted(members, key=lambda t: (hashlib.sha256(f"42:{t}".encode("ascii")).hexdigest(), int(t)))[:k]
            got = [row["task_id"] for row in sample if row["group"] == group]
            self.assertEqual(sorted(got, key=int), sorted(expected, key=int))
        # Golden: pins the method itself, so a different hash input or ordering fails here.
        self.assertEqual([row["task_id"] for row in sample if row["group"] == "43"], ["86", "88", "94"])

    def test_ids_sha256_is_membership_only(self) -> None:
        self.assertEqual(frame.ids_sha256(["10", "9", "100"]), frame.ids_sha256(["9", "10", "100"]))
        self.assertEqual(frame.ids_sha256(["9", "10"]), __import__("hashlib").sha256(b"9\n10\n").hexdigest())
        self.assertNotEqual(frame.ids_sha256(["9", "10"]), frame.ids_sha256(["9", "11"]))
        for bad in (["9", "9"], ["9", "x"], [9]):
            with self.assertRaises(frame.FrameError):
                frame.ids_sha256(bad)


class TestFreezeAndDraw(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.origin = self.tmp / "origin.git"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "remote", "add", "origin", str(self.origin))
        self.frame_file = self.repo / frame.FRAME_FILE
        self.rows = rows_for({"11": 60, "13": 25, "43": 15})
        frame.write_jsonl(self.frame_file, self.rows)
        git(self.repo, "add", frame.FRAME_FILE)
        git(self.repo, "commit", "-q", "-m", "frame")
        self.net = FakeNet().install(self)

    def cli(self, *argv: str, repo: Path | None = None) -> tuple[int, str, str]:
        return run_cli("frame", *argv[:1], "--frame-dir", str(repo or self.repo), *argv[1:])

    def publish(self) -> None:
        git(self.repo, "push", "-q", "origin", "HEAD:main")
        git(self.repo, "fetch", "-q", "origin")

    def freeze_and_commit(self, publish: bool = True) -> dict:
        code, _, err = self.cli("freeze")
        self.assertEqual(code, 0, err)
        git(self.repo, "add", frame.LOCK_FILE)
        git(self.repo, "commit", "-q", "-m", "lock")
        if publish:
            self.publish()
        return json.loads((self.repo / frame.LOCK_FILE).read_text(encoding="utf-8"))

    def refused(self, *argv: str) -> str:
        code, _, err = self.cli("draw", *argv)
        self.assertEqual(code, 1, err)
        self.assertTrue(err.startswith(frame.FREEZE_FIRST), err)
        self.assertFalse((self.repo / frame.SAMPLE_FILE).exists())
        return err

    def test_draw_before_freeze_is_refused(self) -> None:
        code, out, err = self.cli("draw", "--n", "10")
        self.assertNotEqual(code, 0)
        self.assertEqual(err.strip(), "freeze the frame first")
        self.assertFalse((self.repo / frame.SAMPLE_FILE).exists())

    def test_draw_after_frame_changed_is_refused(self) -> None:
        self.freeze_and_commit()
        with self.frame_file.open("a", encoding="utf-8") as fh:
            fh.write('{"group": "43", "task_id": "999", "task": "late"}\n')
        self.assertIn("uncommitted changes", self.refused("--n", "10"))
        git(self.repo, "commit", "-q", "-am", "late task")
        self.assertIn("changed after the freeze", self.refused("--n", "10"))

    def test_draw_refuses_an_uncommitted_lock(self) -> None:
        self.assertEqual(self.cli("freeze")[0], 0)
        self.assertIn("not committed", self.refused("--n", "10"))

    def test_draw_refuses_a_lock_not_yet_on_origin_main(self) -> None:
        self.freeze_and_commit(publish=False)
        self.assertIn("origin/main is missing", self.refused("--n", "10"))
        git(self.repo, "push", "-q", "origin", "HEAD~1:refs/heads/main")
        git(self.repo, "fetch", "-q", "origin")
        self.assertIn("0 commits on origin/main", self.refused("--n", "10"))
        self.publish()
        self.assertEqual(self.cli("draw", "--n", "10")[0], 0)

    def test_draw_refuses_a_second_lock_commit(self) -> None:
        self.freeze_and_commit()
        lock = (self.repo / frame.LOCK_FILE).read_text(encoding="utf-8")
        (self.repo / frame.LOCK_FILE).write_text(lock.replace('"tasks"', '"note": "x", "tasks"'), encoding="utf-8")
        git(self.repo, "commit", "-q", "-am", "relock")
        self.publish()
        self.assertIn("2 commits on origin/main", self.refused("--n", "10"))

    def test_freeze_runs_once(self) -> None:
        self.freeze_and_commit()
        # Membership unchanged, bytes changed: the old exploit re-rolled the seed this way.
        self.frame_file.write_text(self.frame_file.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        git(self.repo, "commit", "-q", "-am", "whitespace")
        code, _, err = self.cli("freeze")
        self.assertEqual(code, 1)
        self.assertIn("already exists in git history", err)

    def test_freeze_refuses_a_lock_on_any_branch(self) -> None:
        git(self.repo, "checkout", "-q", "-b", "side")
        self.freeze_and_commit(publish=False)
        git(self.repo, "checkout", "-q", "main")
        code, _, err = self.cli("freeze")
        self.assertEqual(code, 1)
        self.assertIn("already exists in git history", err)

    def test_seed_depends_only_on_membership(self) -> None:
        first = frame.freeze(self.repo)
        (self.repo / frame.LOCK_FILE).unlink()
        reordered = "\n".join(json.dumps(row) for row in reversed(self.rows)) + "\n\n"
        self.frame_file.write_text(reordered, encoding="utf-8")
        git(self.repo, "commit", "-q", "-am", "reformat")
        second = frame.freeze(self.repo)
        self.assertNotEqual(first["sha256"], second["sha256"])
        self.assertEqual(first["ids_sha256"], second["ids_sha256"])
        self.assertEqual(first["ids_sha256"], frame.ids_sha256([row["task_id"] for row in self.rows]))

    def test_forged_lock_hash_is_refused(self) -> None:
        lock = frame.freeze(self.repo)
        smaller = self.rows[:-50]
        frame.write_jsonl(self.frame_file, smaller)
        git(self.repo, "commit", "-q", "-am", "drop 50")
        lock["sha256"] = frame.sha256_file(self.frame_file)
        lock["ids_sha256"] = frame.ids_sha256([row["task_id"] for row in smaller])
        frame.write_json(self.repo / frame.LOCK_FILE, lock)
        git(self.repo, "add", frame.LOCK_FILE)
        git(self.repo, "commit", "-q", "-m", "lock")
        self.publish()
        self.assertIn("does not match the locked sha256", self.refused("--n", "10"))

    def test_draw_refuses_a_lock_commit_outside_history(self) -> None:
        # A real commit with the same frame, on a side branch: only the ancestry check can catch it.
        git(self.repo, "checkout", "-q", "-b", "side")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "side")
        side = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "checkout", "-q", "main")
        lock = frame.freeze(self.repo)
        lock["commit"] = side
        frame.write_json(self.repo / frame.LOCK_FILE, lock)
        git(self.repo, "add", frame.LOCK_FILE)
        git(self.repo, "commit", "-q", "-m", "lock")
        self.publish()
        self.assertIn(f"locked commit {side[:12]} is not an ancestor", self.refused("--n", "10"))

    def test_crlf_checkout_gives_the_same_lock(self) -> None:
        self.publish()
        clone = self.tmp / "crlf"
        subprocess.run(["git", "-c", "core.autocrlf=true", "clone", "-q", str(self.origin), str(clone)],
                       check=True, capture_output=True, env=GIT_ENV)
        git(clone, "config", "core.autocrlf", "true")
        self.assertIn(b"\r\n", (clone / frame.FRAME_FILE).read_bytes())
        self.assertEqual(git(clone, "status", "--porcelain"), "")
        here, there = frame.freeze(self.repo), frame.freeze(clone)
        self.assertEqual(here, there)

    def test_real_frame_files_stay_lf(self) -> None:
        paths = [f"research/frame/{name}" for name in (frame.FRAME_FILE, frame.LOCK_FILE, "RUBRIC.md")]
        out = git(ROOT, "check-attr", "text", "eol", "--", *paths)
        for path in paths:
            self.assertIn(f"{path}: text: set", out)
            self.assertIn(f"{path}: eol: lf", out)

    def test_freeze_refuses_uncommitted_changes(self) -> None:
        with self.frame_file.open("a", encoding="utf-8") as fh:
            fh.write("\n")
        code, _, err = self.cli("freeze")
        self.assertEqual(code, 1)
        self.assertIn("uncommitted changes", err)
        self.assertFalse((self.repo / frame.LOCK_FILE).exists())

    def meta(self) -> dict:
        return json.loads((self.repo / frame.SAMPLE_META_FILE).read_text(encoding="utf-8"))

    def sample_ids(self) -> set[str]:
        return {row["task_id"] for row in frame.read_jsonl(self.repo / frame.SAMPLE_FILE)}

    def test_same_frame_gives_the_same_sample(self) -> None:
        self.freeze_and_commit()
        self.assertEqual(self.cli("draw", "--n", "20")[0], 0)
        first = (self.repo / frame.SAMPLE_FILE).read_bytes()
        self.assertEqual(self.cli("draw", "--n", "20")[0], 0)
        self.assertEqual((self.repo / frame.SAMPLE_FILE).read_bytes(), first)
        meta = self.meta()
        self.assertEqual(meta["per_group"], {"11": 12, "13": 5, "43": 3})
        lock_commit = git(self.repo, "rev-parse", "HEAD")
        expected = hashlib.sha256(f"{lock_commit}{self.net.randomness}".encode("ascii")).hexdigest()
        self.assertEqual((meta["lock_commit"], meta["seed_sha256"]), (lock_commit, expected))
        self.assertEqual(meta["seed"], int(expected, 16) % 2**63)
        self.assertFalse(meta["whole_frame"])

    def test_seed_cannot_be_computed_from_the_frame(self) -> None:
        # N1: the old seed hashed frame membership, so the sample could be previewed before the freeze.
        lock = self.freeze_and_commit()
        preview, _ = frame.draw_sample(self.rows, 20, frame.seed_from_sha256(lock["ids_sha256"]))
        self.assertEqual(self.cli("draw", "--n", "20")[0], 0)
        self.assertNotEqual(self.meta()["seed"], frame.seed_from_sha256(lock["ids_sha256"]))
        self.assertNotEqual(self.sample_ids(), {row["task_id"] for row in preview})
        first = self.sample_ids()
        self.net.signature = "cd" * 48
        self.assertEqual(self.cli("draw", "--n", "20")[0], 0)
        self.assertNotEqual(self.sample_ids(), first)

    def test_membership_change_does_not_re_roll_the_rest(self) -> None:
        # With the beacon seed fixed, dropping one task moves only that task (and its replacement).
        self.freeze_and_commit()
        self.assertEqual(self.cli("draw", "--n", "20")[0], 0)
        seed, sample = self.meta()["seed"], self.sample_ids()
        unsampled = next(row for row in self.rows if row["task_id"] not in sample and row["group"] == "11")
        sampled = next(row for row in self.rows if row["task_id"] in sample and row["group"] == "11")
        same, _ = frame.draw_sample([row for row in self.rows if row is not unsampled], 20, seed)
        self.assertEqual({row["task_id"] for row in same}, sample)
        moved, _ = frame.draw_sample([row for row in self.rows if row is not sampled], 20, seed)
        moved_ids = {row["task_id"] for row in moved}
        self.assertEqual(sample - moved_ids, {sampled["task_id"]})
        self.assertEqual(len(moved_ids - sample), 1)

    def test_round_is_the_first_at_least_a_minute_after_the_merge(self) -> None:
        self.freeze_and_commit()
        self.assertEqual(self.cli("draw", "--n", "20")[0], 0)
        beacon = self.meta()["beacon"]
        r = beacon["round"]
        self.assertGreaterEqual(frame.round_time(r), MERGED_TS + 60)
        self.assertLess(frame.round_time(r - 1), MERGED_TS + 60)
        self.assertEqual(self.net.urls[-2:], [f"{relay}/{frame.DRAND_CHAIN}/public/{r}" for relay in frame.DRAND_RELAYS])
        self.assertEqual(beacon["merged_at"], MERGED_AT)
        self.assertEqual((beacon["pull_request"], beacon["randomness"], beacon["signature"]),
                         (7, self.net.randomness, self.net.signature))
        self.assertEqual(beacon["relays"], list(frame.DRAND_RELAYS))
        self.assertEqual(frame.first_round_at_or_after(frame.DRAND_GENESIS), 1)
        self.assertEqual(frame.first_round_at_or_after(frame.DRAND_GENESIS + 3), 2)
        self.assertEqual(frame.first_round_at_or_after(frame.DRAND_GENESIS + 4), 3)

    def beacon_refused(self, text: str) -> None:
        code, _, err = self.cli("draw", "--n", "20")
        self.assertEqual(code, 1, err)
        self.assertIn(text, err)
        self.assertFalse((self.repo / frame.SAMPLE_FILE).exists())

    def test_draw_waits_for_the_round(self) -> None:
        self.freeze_and_commit()
        r = frame.first_round_at_or_after(MERGED_TS + 60)
        self.net.now = MERGED_TS + 30.0
        self.beacon_refused(f"round {r} not yet published; draw after {frame.iso_utc(frame.round_time(r))}")
        self.assertEqual(self.net.urls, [])
        self.net.now = MERGED_TS + 3600.0
        self.net.overrides[f"{frame.DRAND_RELAYS[1]}/{frame.DRAND_CHAIN}/public/{r}"] = None
        self.beacon_refused(f"round {r} not yet published")

    def test_relays_must_agree_and_hash_their_signature(self) -> None:
        self.freeze_and_commit()
        r = frame.first_round_at_or_after(MERGED_TS + 60)
        second = f"{frame.DRAND_RELAYS[1]}/{frame.DRAND_CHAIN}/public/{r}"
        other = "ef" * 48
        self.net.overrides[second] = {"round": r, "signature": other,
                                      "randomness": hashlib.sha256(bytes.fromhex(other)).hexdigest()}
        self.beacon_refused("relays disagree")
        self.net.overrides[second] = {"round": r, "signature": self.net.signature, "randomness": "00" * 32}
        self.beacon_refused("not the SHA-256 of its signature")
        self.net.overrides[second] = {"round": r + 1, "signature": self.net.signature, "randomness": self.net.randomness}
        self.beacon_refused(f"did not return round {r}")

    def test_lock_must_land_by_pull_request(self) -> None:
        self.freeze_and_commit()
        for pulls in ([], [{"number": 8, "merged_at": None, "base": {"ref": "main"}}],
                      [{"number": 9, "merged_at": MERGED_AT, "base": {"ref": "frame/core"}}]):
            self.net.pulls = pulls
            self.beacon_refused("without a merged pull request")
        self.net.pulls = [{"number": 11, "merged_at": "2026-12-02T00:00:00Z", "base": {"ref": "main"}},
                          {"number": 10, "merged_at": MERGED_AT, "base": {"ref": "main"}}]
        self.assertEqual(self.cli("draw", "--n", "20")[0], 0)
        self.assertEqual(self.meta()["beacon"]["pull_request"], 10)

    def test_shallow_clone_asks_for_full_history(self) -> None:
        self.freeze_and_commit()
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "later")
        self.publish()
        clone = self.tmp / "shallow"
        subprocess.run(["git", "clone", "-q", "--depth", "1", f"file://{self.origin}", str(clone)],
                       check=True, capture_output=True, env=GIT_ENV)
        code, _, err = self.cli("draw", "--n", "20", repo=clone)
        self.assertEqual(code, 1)
        self.assertIn("history too shallow; fetch full history", err)
        self.assertNotIn("not an ancestor", err)

    def test_github_remote_and_relay_fetch(self) -> None:
        for url in ("https://github.com/acme/widgets.git", "git@github.com:acme/widgets.git"):
            git(self.repo, "remote", "set-url", "origin", url)
            self.assertEqual(frame.github_repo(self.repo), "acme/widgets")
        git(self.repo, "remote", "set-url", "origin", "https://example.invalid/acme/widgets.git")
        with self.assertRaises(frame.FrameError):
            frame.github_repo(self.repo)
        body = io.BytesIO(json.dumps({"round": 5}).encode())
        with mock.patch("urllib.request.urlopen", return_value=body) as opened:
            self.assertEqual(FETCH_JSON("https://relay.invalid/x"), {"round": 5})
        self.assertEqual(opened.call_args.args[0].full_url, "https://relay.invalid/x")
        not_found = frame.urllib.error.HTTPError("https://relay.invalid/x", 425, "Too Early", {}, None)
        with mock.patch("urllib.request.urlopen", side_effect=not_found):
            self.assertIsNone(FETCH_JSON("https://relay.invalid/x"))

    def test_rubric_states_the_beacon_the_code_uses(self) -> None:
        text = " ".join((ROOT / "research" / "frame" / "RUBRIC.md").read_text(encoding="utf-8").split())
        for fact in (frame.DRAND_CHAIN, f"genesis {frame.DRAND_GENESIS}", f"period {frame.DRAND_PERIOD} seconds",
                     f"`M + {frame.BEACON_DELAY}` seconds", *frame.DRAND_RELAYS):
            self.assertIn(fact, text)

    def test_default_size_uses_a_small_frame_whole(self) -> None:
        self.freeze_and_commit()
        code, out, err = self.cli("draw")
        self.assertEqual(code, 0, err)
        meta = json.loads((self.repo / frame.SAMPLE_META_FILE).read_text(encoding="utf-8"))
        self.assertEqual((meta["n"], meta["whole_frame"]), (100, True))
        self.assertEqual(len(frame.read_jsonl(self.repo / frame.SAMPLE_FILE)), 100)

    def test_real_frame_refuses_another_size(self) -> None:
        code, _, err = run_cli("frame", "draw", "--n", "10")
        self.assertEqual(code, 1)
        self.assertIn(f"draws exactly {frame.SAMPLE_SIZE}", err)
        with self.assertRaises(frame.FrameError) as ctx:
            frame.draw(frame.default_frame_dir(), frame.SAMPLE_SIZE + 1)
        self.assertIn("draws exactly", str(ctx.exception))

    def test_seed_fits_in_63_bits(self) -> None:
        self.assertLess(frame.seed_from_sha256("f" * 64), 2**63)


if __name__ == "__main__":
    unittest.main()
