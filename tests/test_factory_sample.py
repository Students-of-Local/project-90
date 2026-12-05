"""The sample dial and stage strip posts: which sample tasks count as certified, failed or in progress."""
from __future__ import annotations

import ast
import inspect
import io
import json
import logging
import os
import subprocess
import threading
import unittest
import urllib.error
from datetime import datetime, timezone
from unittest import mock

from p90.factory import grade as grade_module
from p90.factory import sample as sample_module
from p90.factory.credits import ADMIN_ENV, stop_all
from p90.factory.sample import (PIPELINE_URL_ENV, SAMPLE_URL_ENV, SampleEmitter, TaskIds, pipeline_body,
                                sample_body, sample_states)
from tests.test_factory_credits import FIXTURE
from tests.test_factory_queue import QueueHarness

SAMPLE = [{"task_id": str(100 + n), "task": f"task {n}"} for n in range(1, 6)]  # positions 1 to 5, ids 101 to 105
FRAME_SHA = "ab" * 32
NOW = datetime(2026, 12, 1, 6, 30, tzinfo=timezone.utc)


def unreadable(*args: str) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(["git", *args], 128, b"", b"fatal: path does not exist")


def family(family_id: str, status: str, reason: str = "", commit: str = "") -> dict:
    return {"id": family_id, "status": status, "parked_reason": reason, "last_commit": commit}


class SampleStatesCase(unittest.TestCase):
    def states(self, rows: list[dict], certified: set[str] = frozenset(), task_ids=None) -> dict[int, str]:
        result = sample_states(rows, SAMPLE, set(certified), task_ids or TaskIds(SAMPLE, unreadable))
        body = sample_body(result, SAMPLE, FRAME_SHA)  # case 14: every body keeps the hub contract
        counts = [body["certified"], body["failed"], body["in_progress"]]
        self.assertTrue(all(isinstance(count, int) and count >= 0 for count in counts))
        self.assertLessEqual(sum(counts), body["n"])
        return result

    def test_1_a_certified_skill_certifies_its_sample_task(self) -> None:
        states = self.states([], {"102"})
        self.assertEqual(states, {2: "certified"})
        self.assertEqual(sample_body(states, SAMPLE, FRAME_SHA),
                         {"n": 5, "certified": 1, "failed": 0, "in_progress": 0, "frame_sha": FRAME_SHA})

    def test_2_a_running_family_is_in_progress(self) -> None:
        self.assertEqual(self.states([family("s0003", "running")]), {3: "in_progress"})

    def test_3_a_done_family_with_an_open_pr_is_still_in_progress(self) -> None:
        self.assertEqual(self.states([family("s0003", "done")]), {3: "in_progress"})

    def test_4_a_held_out_park_is_failed(self) -> None:
        self.assertEqual(self.states([family("s0004", "failed", "held-out: 7 failures of 30 trials")]), {4: "failed"})

    def test_5_a_coverage_verdict_park_is_failed(self) -> None:
        rows = [family("s0004", "failed", "coverage verdict: samples 4 not represented")]
        self.assertEqual(self.states(rows), {4: "failed"})

    def test_4b_an_attempt_limit_has_no_verdict_and_stays_untested(self) -> None:
        self.assertEqual(self.states([family("s0004", "failed", "attempt limit")]), {})

    def test_4c_a_rerun_after_an_errored_attempt_has_no_verdict_and_stays_untested(self) -> None:
        self.assertEqual(self.states([family("s0004", "failed", "held-out rerun of an unchanged skill")]), {})

    def test_4d_reused_held_out_cases_have_no_verdict_and_stay_untested(self) -> None:
        self.assertEqual(self.states([family("s0004", "failed", "held-out cases reused")]), {})

    def test_4e_a_failed_certify_is_failed(self) -> None:
        self.assertEqual(self.states([family("s0004", "failed", "not certified: 2 reasons")]), {4: "failed"})

    def test_6_a_gate_park_never_reached_a_student_and_stays_untested(self) -> None:
        self.assertEqual(self.states([family("s0004", "failed", "gate answer failed: row 1")]), {})

    def test_7_named_families_cover_rows_by_task_id_and_the_higher_state_wins(self) -> None:
        covers = {"invoices": ["101", "105"], "receipts": ["105"]}
        rows = [family("invoices", "failed", "held-out: 1 failures of 30 trials"), family("receipts", "running")]
        self.assertEqual(self.states(rows, task_ids=lambda row: covers[row["id"]]), {1: "failed", 5: "in_progress"})

    def test_8_certified_beats_a_failed_family(self) -> None:
        rows = [family("s0002", "failed", "held-out: 2 failures of 30 trials")]
        self.assertEqual(self.states(rows, {"102"}), {2: "certified"})
        self.assertEqual(self.states([family("s0002", "running")], {"102"}), {2: "certified"})  # and an open family

    def test_9_a_task_id_outside_the_sample_is_ignored(self) -> None:
        rows = [family("other", "running")]
        self.assertEqual(self.states(rows, task_ids=lambda row: ["999", "103"]), {3: "in_progress"})


class HeldoutReasonsCase(unittest.TestCase):
    def test_every_heldout_failed_reason_starts_with_an_exported_constant(self) -> None:
        names = {name for name, value in vars(grade_module).items()
                 if isinstance(value, str) and value in grade_module.HELDOUT_FAILED_REASONS}
        tree = ast.parse(inspect.getsource(grade_module))
        verdict = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "heldout_verdict")
        assigned = {target.id: node.value for node in ast.walk(tree) if isinstance(node, ast.Assign)
                    for target in node.targets if isinstance(target, ast.Name)}

        def known(node: ast.expr) -> bool:
            if isinstance(node, ast.IfExp):
                return known(node.body) and known(node.orelse)
            if isinstance(node, ast.JoinedStr):
                return bool(node.values) and known(getattr(node.values[0], "value", node.values[0]))
            if isinstance(node, ast.Constant):
                return isinstance(node.value, str) and node.value.startswith(grade_module.HELDOUT_FAILED_REASONS)
            if isinstance(node, ast.Name) and node.id in names:
                return True
            source = assigned.get(getattr(node, "id", ""))  # a verdict's own reason, from heldout_verdict
            return (isinstance(source, ast.Call) and getattr(source.func, "id", "") == "heldout_verdict"
                    and all(known(r.value) for r in ast.walk(verdict) if isinstance(r, ast.Return) and r.value
                            and not (isinstance(r.value, ast.Constant) and r.value.value is None)))

        raises = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                  and getattr(node.func, "id", "") == "HeldoutFailed"]
        self.assertGreaterEqual(len(raises), 7)
        for node in raises:
            self.assertTrue(node.args and known(node.args[0]), f"grade.py line {node.lineno}: reason not in the tuple")
        self.assertTrue(set(grade_module.VERDICT_PREFIXES) < set(grade_module.HELDOUT_FAILED_REASONS))


class TaskIdsCase(QueueHarness):
    def test_10_manifest_ids_at_the_commit_else_the_sample_position_from_the_family_id(self) -> None:
        manifest = self.repo / "skills" / "named" / "manifest.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text(json.dumps({"id": "named", "onet_task_ids": [104]}))
        self.git(self.repo, "add", "-A")
        self.git(self.repo, "commit", "-q", "-m", "named")
        commit = self.git(self.repo, "rev-parse", "HEAD")
        calls: list[tuple] = []
        task_ids = TaskIds(SAMPLE, lambda *args: calls.append(args) or self.queue._run_git(*args))
        self.assertEqual(task_ids(family("named", "running", commit=commit)), ["104"])
        self.assertEqual(task_ids(family("named", "running", commit=commit)), ["104"])
        self.assertEqual(len(calls), 1)  # each commit is read once
        self.assertEqual(task_ids(family("s0002", "running", commit=commit)), ["102"])  # no manifest at that commit
        self.assertEqual(task_ids(family("s0002", "running")), ["102"])  # no commit at all
        self.assertEqual(task_ids(family("foo", "running", commit=commit)), [])
        self.assertEqual(task_ids(family("s0009", "running")), [])  # past the end of the sample


class CertifiedIdsCase(QueueHarness):
    def commit(self, files: dict[str, dict], message: str) -> None:
        for path, data in files.items():
            (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / path).write_text(json.dumps(data))
        self.git(self.repo, "add", "-A")
        self.git(self.repo, "commit", "-q", "-m", message)
        self.git(self.repo, "push", "-q", "origin", "HEAD:main")

    def test_certified_ids_come_from_certs_on_origin_main_not_the_working_tree(self) -> None:
        self.commit({
            "results/good/p90-cert.json": {"skill_id": "good", "certified": True},
            "skills/good/manifest.json": {"id": "good", "onet_task_ids": ["101", 103]},
            "results/bad/p90-cert.json": {"skill_id": "bad", "certified": False},
            "skills/bad/manifest.json": {"id": "bad", "onet_task_ids": ["102"]},
            "results/old/p90-cert.json": {"skill_id": "old", "certified": True},
            "skills/old/manifest.json": {"id": "old"},
        }, "certs")
        emitter = SampleEmitter(self.queue)
        self.assertEqual(emitter.certified(), {"101", "103"})
        self.commit({"results/new/p90-cert.json": {"skill_id": "new", "certified": True},
                     "skills/new/manifest.json": {"id": "new", "onet_task_ids": ["105"]}}, "merged")
        self.git(self.repo, "reset", "-q", "--hard", "HEAD~1")  # the checkout never moves; origin/main does
        with mock.patch.object(sample_module, "certified_ids", wraps=sample_module.certified_ids) as read:
            self.assertEqual(emitter.certified(), {"101", "103", "105"})
            self.assertEqual(emitter.certified(), {"101", "103", "105"})
        self.assertEqual(read.call_count, 1)  # read once per origin/main sha
        self.assertFalse((self.repo / "results" / "new").exists())


    def test_a_cert_merged_elsewhere_reaches_the_dial_by_a_fetch_once_per_interval(self) -> None:
        emitter = SampleEmitter(self.queue)
        with mock.patch.object(self.queue, "_repo_lock", wraps=self.queue._repo_lock) as lock:
            self.assertEqual(emitter.certified(), set())
        self.assertEqual(lock.call_count, 1)  # the fetch holds the queue's repo lock
        other = self.root / "other"
        self.git(self.root, "clone", "-q", str(self.origin), str(other))
        for path, data in {"results/new/p90-cert.json": {"skill_id": "new", "certified": True},
                           "skills/new/manifest.json": {"id": "new", "onet_task_ids": ["104"]}}.items():
            (other / path).parent.mkdir(parents=True, exist_ok=True)
            (other / path).write_text(json.dumps(data))
        self.git(other, "add", "-A")
        self.git(other, "commit", "-q", "-m", "merged elsewhere")
        self.git(other, "push", "-q", "origin", "HEAD:main")
        self.assertEqual(emitter.certified(), set())  # fetched once already this interval
        emitter._fetched_at -= emitter.interval
        self.assertEqual(emitter.certified(), {"104"})
        emitter._fetched_at -= emitter.interval
        self.git(self.repo, "remote", "set-url", "origin", str(self.root / "gone.git"))
        with self.assertLogs("p90.factory", logging.WARNING) as logs:
            self.assertEqual(emitter.certified(), {"104"})  # a failed fetch keeps the last origin/main
        self.assertEqual(logs.output, ["WARNING:p90.factory:sample: origin main not fetched: git exit 128"])


class PipelineBodyCase(unittest.TestCase):
    def test_11_pipeline_counts_graded_tasks_against_the_sample(self) -> None:
        states = {1: "certified", 2: "failed", 3: "in_progress", 4: "certified"}
        self.assertEqual(pipeline_body(states, 5, NOW),
                         {"stage": "authoring", "done": 3, "total": 5, "updated_utc": "2026-12-01T06:30:00Z"})


class SampleEmitterCase(QueueHarness):
    def setUp(self) -> None:
        super().setUp()
        self.queue.progress = lambda event: None
        self.queue.now = lambda: NOW
        frame = self.repo / "research" / "frame"
        frame.mkdir(parents=True)
        (frame / "sample.jsonl").write_text("".join(json.dumps(row) + "\n" for row in SAMPLE))
        (frame / "sample.meta.json").write_text(json.dumps({"frame_sha256": FRAME_SHA}))
        patcher = mock.patch.object(sample_module, "certified_ids", return_value={"101"})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.posts: list[tuple[str, dict]] = []

    def fake_post(self, url: str, bearer: str, body: dict, *args) -> dict:
        self.posts.append((url, body))
        if url.endswith("/api/sample"):
            raise urllib.error.HTTPError(url, 500, "Server Error", {}, io.BytesIO(b'{"error": "down"}'))
        return {}

    def test_12_no_admin_token_starts_no_thread_and_posts_nothing(self) -> None:
        os.environ.pop(ADMIN_ENV, None)
        emitter = SampleEmitter(self.queue)
        with mock.patch.object(sample_module, "_post_json", self.fake_post):
            self.assertFalse(emitter.start())
            emitter.stop()
        self.assertIsNone(emitter._thread)
        self.assertEqual(self.posts, [])

    def test_13_a_failed_sample_post_still_posts_the_pipeline(self) -> None:
        os.environ.update({ADMIN_ENV: FIXTURE, SAMPLE_URL_ENV: "https://hub.invalid/p90/api/sample",
                           PIPELINE_URL_ENV: "https://hub.invalid/p90/api/pipeline"})
        emitter = SampleEmitter(self.queue, interval=60)
        with mock.patch.object(sample_module, "_post_json", self.fake_post), \
                self.assertLogs("p90.factory", logging.WARNING) as logs:
            self.assertTrue(emitter.start())
            emitter.stop()
        self.assertEqual([url.rsplit("/", 1)[1] for url, _ in self.posts], ["sample", "pipeline"])
        self.assertEqual(self.posts[0][1], {"n": 5, "certified": 1, "failed": 0, "in_progress": 0, "frame_sha": FRAME_SHA})
        self.assertEqual(self.posts[1][1], {"stage": "authoring", "done": 1, "total": 5, "updated_utc": "2026-12-01T06:30:00Z"})
        self.assertEqual(len(logs.output), 1)
        self.assertIn("sample not posted: HTTP 500", logs.output[0])
        self.assertNotIn(FIXTURE, "".join(logs.output))

    def test_stop_signals_every_poster_before_joining_any(self) -> None:
        posters = [SampleEmitter(self.queue), SampleEmitter(self.queue)]
        seen: list[bool] = []

        def first() -> None:
            posters[0]._stop.wait(5)
            seen.append(posters[1]._stop.wait(1))  # the second is signalled while the first is joined

        posters[0]._thread = threading.Thread(target=first, daemon=True)
        posters[1]._thread = threading.Thread(target=posters[1]._stop.wait, args=(5,), daemon=True)
        for poster in posters:
            poster._thread.start()
        stop_all(*posters)
        self.assertEqual(seen, [True])

    def test_default_interval_and_urls(self) -> None:
        for name in (SAMPLE_URL_ENV, PIPELINE_URL_ENV):
            os.environ.pop(name, None)
        self.assertEqual(SampleEmitter(self.queue).interval, 300)
        self.assertEqual([url.split("/p90/", 1)[1] for url in SampleEmitter.urls()], ["api/sample", "api/pipeline"])


if __name__ == "__main__":
    unittest.main()
