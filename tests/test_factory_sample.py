"""The sample dial and stage strip posts: which sample tasks count as certified, failed or in progress."""
from __future__ import annotations

import io
import json
import logging
import os
import subprocess
import unittest
import urllib.error
from datetime import datetime, timezone
from unittest import mock

from p90.factory import sample as sample_module
from p90.factory.credits import ADMIN_ENV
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

    def test_default_interval_and_urls(self) -> None:
        for name in (SAMPLE_URL_ENV, PIPELINE_URL_ENV):
            os.environ.pop(name, None)
        self.assertEqual(SampleEmitter(self.queue).interval, 300)
        self.assertEqual([url.split("/p90/", 1)[1] for url in SampleEmitter.urls()], ["api/sample", "api/pipeline"])


if __name__ == "__main__":
    unittest.main()
