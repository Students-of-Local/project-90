"""`p90 frame label`: the C2 case table, one test per row, with fake SDK clients and no network."""
from __future__ import annotations

import json
import os
import shutil
import stat
import tempfile
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest import mock

from p90.factory import sdk_providers
from p90.factory.lanes import load_lanes
from p90.factory.ledger import Ledger
from p90.factory.providers import ProviderError, Reply
from p90.factory.sdk_providers import BulkItem, BulkPoll
from p90.frame_label import LabelRun
from tests.test_factory_providers import FakeAPI
from tests.test_factory_providers import ENV as SDK_ENV
from tests.test_factory_sdk import lane as sdk_lane
from tests.test_factory_sdk import message, needs

KEYS = {"P90_CLAUDE_1_KEY": "sk-fake-claude-one-0123", "P90_CLAUDE_2_KEY": "sk-fake-claude-two-4567",
        "P90_GEMINI_1_KEY": "fake-gemini-key-89ab"}
NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
SYSTEM = "RUBRIC-TEXT-" + "r" * 2988  # 3000 chars
MODELS = {"haiku": "claude-haiku-5-5", "flashlite": "gemini-3.1-flash-lite"}


def rows(n: int, labeler: str = "haiku", max_tokens: int = 400) -> list[dict]:
    return [{"custom_id": f"{labeler}-{i}", "labeler": labeler, "model": MODELS[labeler], "task_id": str(i),
             "temperature": 0, "max_tokens": max_tokens, "system": SYSTEM, "user": f"STATEMENT-TEXT-{i:05d}"}
            for i in range(1, n + 1)]


def label(i: int) -> str:
    return json.dumps({"task_id": str(i), "a": True, "b": True, "c": True, "in_frame": True, "reason": "ok"})


class FakeBulk:
    """Ends every batch on the first poll; `fail` maps custom_id to how many times it errors first."""

    def __init__(self, fail: dict | None = None, raise_on_submit: BaseException | None = None, ok_submits: int = 0):
        self.fail, self.raise_on_submit, self.ok_submits = dict(fail or {}), raise_on_submit, ok_submits
        self.submits: list[tuple[str, list[str]]] = []
        self.batches: dict[str, list[str]] = {}
        self.polls = 0

    def submit_bulk(self, lane, model, requests, *, env):
        assert env[lane.key_env] == KEYS[lane.key_env]
        ids = [r["custom_id"] for r in requests]
        self.submits.append((lane.id, ids))
        if self.raise_on_submit and len(self.submits) > self.ok_submits:
            raise self.raise_on_submit
        batch_id = f"batch-{len(self.submits)}"
        self.batches[batch_id] = ids
        return batch_id

    def poll_bulk(self, lane, batch_id, *, env):
        self.polls += 1
        items = []
        for cid in self.batches[batch_id]:
            if self.fail.get(cid, 0) > 0:
                self.fail[cid] -= 1
                items.append(BulkItem(cid, None, "errored"))
            else:
                items.append(BulkItem(cid, Reply(label(int(cid.split("-")[1])), 1000, 40, 0, "r")))
        return BulkPoll(True, {"succeeded": len(items)}, tuple(items))


class LabelCase(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(dir=os.environ.get("TMPDIR")))
        self.addCleanup(shutil.rmtree, self.dir)
        self.cfg = load_lanes()
        self.ledger = Ledger(self.dir / "state", secrets=KEYS.values(), cfg=self.cfg)
        self.out: list[str] = []
        self.ingested: list[list[str]] = []

    def ingest(self, path: Path):
        self.ingested.append(path.read_text().splitlines())
        return len(self.ingested[-1]), 0, []

    def runner(self, data: list[dict], bulk: FakeBulk, labeler: str = "haiku", **kw) -> LabelRun:
        return LabelRun(labeler, data, runs_dir=self.dir / "runs", ledger=self.ledger, cfg=self.cfg, env=KEYS,
                        bulk=bulk, ingest=self.ingest, now=lambda: NOW, sleep=lambda s: None,
                        echo=self.out.append, **kw)

    def results(self, labeler: str = "haiku") -> list[dict]:
        path = self.dir / "runs" / f"{labeler}.results.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()]

    def test_case01_dry_run_prints_ten_chunks_and_makes_no_call(self) -> None:
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(18838), bulk).dry_run(), 0)
        chunk_lines = [line for line in self.out if line.startswith("chunk ")]
        self.assertEqual(len(chunk_lines), 10)
        # ceil(3020 / 3) = 1007 input tokens at $0.05/M plus 400 output at $0.25/M: $0.00015035 a request.
        self.assertTrue(chunk_lines[0].endswith("(2000) worst case $0.3007"), chunk_lines[0])
        self.assertIn("total worst case $2.8323", self.out[-1])
        self.assertEqual((bulk.submits, bulk.polls), ([], 0))
        self.assertFalse((self.dir / "state").exists())

    def test_case02_one_chunk_completes_ingests_and_settles(self) -> None:
        self.assertEqual(self.runner(rows(5), FakeBulk()).run(), 0)
        self.assertEqual([r["custom_id"] for r in self.results()], [f"haiku-{i}" for i in range(1, 6)])
        self.assertEqual(self.ingested, [[label(i) for i in range(1, 6)]])
        [row] = self.ledger.records()
        self.assertEqual((row["lane"], row["batch_id"], row["tokens_in"], row["tokens_out"]), ("claude-1", "batch-1", 5000, 200))
        self.assertAlmostEqual(row["cost_usd"], 5 * (1000 * 0.05 + 40 * 0.25) / 1e6)
        self.assertEqual(self.ledger.state()["holds"], {})

    def test_case03_budget_refusal_on_claude_1_moves_to_claude_2(self) -> None:
        self.ledger.append(lane="claude-1", model="claude-haiku-5-5", mode="batch", cost_usd=Decimal("189.95"))
        data = rows(1000, max_tokens=1000)  # 1000 requests at $0.00030035 worst case: $0.30
        bulk = FakeBulk()
        self.assertEqual(self.runner(data, bulk).run(), 0)
        self.assertEqual([lane for lane, _ in bulk.submits], ["claude-2"])
        self.assertEqual(self.ledger.spent("claude-1"), Decimal("189.95"))

    def test_case04_flashlite_parks_when_gemini_1_is_exhausted(self) -> None:
        self.ledger.mark_exhausted("gemini-1", "spend cap reached")
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(3, "flashlite"), bulk, "flashlite").run(), 3)
        self.assertIn("parked: gemini-1 exhausted: spend cap reached", self.out)
        self.assertEqual(bulk.submits, [])

    def test_case05_kill_after_submit_never_resubmits_until_reconciled(self) -> None:
        with self.assertRaises(SystemExit):  # killed once the submit went out, before the batch id was saved
            self.runner(rows(6), FakeBulk(raise_on_submit=SystemExit(1)), chunk=3).run()
        [hold] = self.ledger.state()["holds"]
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(6), bulk, chunk=3).run(), 3)
        self.assertEqual(bulk.submits, [("claude-1", ["haiku-4", "haiku-5", "haiku-6"])])
        self.assertTrue(any(f"p90 lanes reconcile {hold}" in line and "--attach 1=" in line for line in self.out))
        self.assertIn(hold, self.ledger.state()["holds"])
        self.ledger.reconcile(hold, "no batch landed", Decimal(0))  # the documented path when none landed
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(6), bulk, chunk=3).run(), 0)
        self.assertEqual(bulk.submits, [("claude-1", ["haiku-1", "haiku-2", "haiku-3"])])

    def test_case05_attach_collects_the_batch_found_in_the_console(self) -> None:
        with self.assertRaises(SystemExit):
            self.runner(rows(2), FakeBulk(raise_on_submit=SystemExit(1))).run()
        bulk = FakeBulk()
        bulk.batches["msgbatch_found"] = ["haiku-1", "haiku-2"]
        self.assertEqual(self.runner(rows(2), bulk).run(["1=msgbatch_found"]), 0)
        self.assertEqual((bulk.submits, len(self.results())), ([], 2))
        self.assertEqual(self.ledger.records()[-1]["batch_id"], "msgbatch_found")

    def test_case06_rerun_after_full_success_makes_no_call(self) -> None:
        self.runner(rows(4), FakeBulk()).run()
        before = (self.dir / "runs" / "haiku.results.jsonl").read_bytes()
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(4), bulk).run(), 0)
        self.assertEqual((bulk.submits, bulk.polls), ([], 0))
        self.assertEqual((self.dir / "runs" / "haiku.results.jsonl").read_bytes(), before)

    def test_case07_errors_retry_once_in_a_chunk_of_their_own(self) -> None:
        bulk = FakeBulk(fail={"haiku-2": 1, "haiku-5": 1, "haiku-9": 1})
        self.assertEqual(self.runner(rows(10), bulk).run(), 0)
        self.assertEqual(len(self.results()), 10)
        self.assertEqual([ids for _, ids in bulk.submits][1], ["haiku-2", "haiku-5", "haiku-9"])
        self.assertEqual(len(bulk.submits), 2)

    def test_case07_a_retry_waits_until_no_fresh_ids_are_left(self) -> None:
        limited = FakeBulk(fail={"haiku-2": 1}, raise_on_submit=ProviderError("rate_limit", "slow"), ok_submits=1)
        self.assertEqual(self.runner(rows(10), limited, chunk=5).run(), 3)  # chunk 2 parked on both lanes
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(10), bulk, chunk=5).run(), 0)
        self.assertEqual([ids for _, ids in bulk.submits], [[f"haiku-{i}" for i in range(6, 11)], ["haiku-2"]])

    def test_case08_second_failure_is_written_to_failed_jsonl(self) -> None:
        bulk = FakeBulk(fail={"haiku-3": 2})
        self.assertEqual(self.runner(rows(4), bulk).run(), 1)
        failed = (self.dir / "runs" / "haiku.failed.jsonl").read_text().splitlines()
        self.assertEqual([json.loads(line) for line in failed], [{"custom_id": "haiku-3", "error": "errored"}])
        self.assertIn("haiku: 3 of 4 labeled, 1 failed;", self.out[-1])
        self.assertEqual(self.ingested, [[label(i) for i in (1, 2, 4)]])

    def test_case11_state_file_is_private_and_written_atomically(self) -> None:
        self.runner(rows(2), FakeBulk()).run()
        path = self.dir / "state" / "frame-label" / "haiku.json"
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        before = path.read_bytes()
        run = self.runner(rows(2), FakeBulk())
        with mock.patch("os.fsync", side_effect=OSError("disk gone")), self.assertRaises(OSError):
            run.save({"labeler": "haiku", "chunks": [], "errors": {"x": "y" * 100000}})
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(sorted(p.name for p in path.parent.iterdir()), ["haiku.json"])

    def test_case12_output_has_no_prompt_text_and_no_key(self) -> None:
        leaky = ProviderError("rate_limit", f"refused for {KEYS['P90_CLAUDE_1_KEY']}")
        self.runner(rows(3), FakeBulk(raise_on_submit=leaky)).run()
        self.runner(rows(3), FakeBulk(fail={"haiku-1": 2})).run()
        self.assertTrue(any("[REDACTED]" in line for line in self.out), self.out)
        text = "\n".join(self.out)
        for secret in (*KEYS.values(), "RUBRIC-TEXT", "STATEMENT-TEXT"):
            self.assertNotIn(secret, text)


@needs("anthropic")
class AnthropicBulkCase(unittest.TestCase):
    def test_case09_one_batch_with_cached_system_and_unique_ids(self) -> None:
        api = FakeAPI(self)
        target = sdk_lane("anthropic", api.url)
        batch = {"id": "msgbatch_1", "type": "message_batch", "processing_status": "ended",
                 "request_counts": {"processing": 0, "succeeded": 1, "errored": 1, "canceled": 0, "expired": 0},
                 "created_at": "2026-12-01T00:00:00Z", "expires_at": "2026-12-02T00:00:00Z", "ended_at": None,
                 "archived_at": None, "cancel_initiated_at": None,
                 "results_url": api.url + "/v1/messages/batches/msgbatch_1/results"}
        rows_out = [{"custom_id": "c1", "result": {"type": "succeeded", "message": message()}},
                    {"custom_id": "c2", "result": {"type": "errored", "error": {"type": "error", "error": {
                        "type": "invalid_request_error", "message": "Your credit balance is too low"}}}}]
        api.replies += [(200, {}, batch), (200, {}, batch), (200, {}, batch),
                        (200, {"content-type": "application/x-jsonl"}, "".join(json.dumps(r) + "\n" for r in rows_out))]
        reqs = [{"custom_id": f"c{i}", "system": "SYS", "user": f"U{i}", "max_tokens": 16, "temperature": 0} for i in (1, 2, 3)]
        self.assertEqual(sdk_providers.submit_bulk(target, "claude-haiku-5-5", reqs, env=SDK_ENV), "msgbatch_1")
        self.assertEqual(len(api.seen), 1)
        path, _, body = api.seen[0]
        sent = json.loads(body)["requests"]
        self.assertTrue(path.endswith("/v1/messages/batches"), path)
        self.assertEqual([r["custom_id"] for r in sent], ["c1", "c2", "c3"])
        for r in sent:
            self.assertEqual(r["params"]["system"], [{"type": "text", "text": "SYS", "cache_control": {"type": "ephemeral"}}])
            self.assertEqual((r["params"]["temperature"], r["params"]["max_tokens"]), (0, 16))
        polled = sdk_providers.poll_bulk(target, "msgbatch_1", env=SDK_ENV)
        self.assertEqual([(i.custom_id, i.reply.text if i.reply else None, i.error) for i in polled.items],
                         [("c1", "OK", ""), ("c2", None, "exhausted")])


@needs("google.genai")
class GeminiBulkCase(unittest.TestCase):
    def test_case10_over_the_inline_limit_uploads_a_jsonl_file(self) -> None:
        api = FakeAPI(self)
        target = sdk_lane("gemini", api.url)
        out = {"key": "c1", "response": {"candidates": [{"content": {"parts": [{"text": "OK"}]}}],
                                          "usageMetadata": {"promptTokenCount": 4, "candidatesTokenCount": 2}}}
        api.replies += [
            (200, {"x-goog-upload-url": "$URL/upload/session"}, {}),
            (200, {"x-goog-upload-status": "final"}, {"file": {"name": "files/in1"}}),
            (200, {}, {"name": "batches/b1", "metadata": {"state": "BATCH_STATE_PENDING"}}),
            (200, {}, {"name": "batches/b1", "metadata": {"state": "BATCH_STATE_SUCCEEDED",
                                                          "output": {"responsesFile": "files/out1"}}}),
            (200, {"content-type": "application/octet-stream"}, json.dumps(out) + "\n"),
        ]
        reqs = [{"custom_id": f"c{i}", "system": "SYS", "user": f"U{i}", "max_tokens": 16, "temperature": 0} for i in (1, 2)]
        with mock.patch.object(sdk_providers, "GEMINI_INLINE_MAX_BYTES", 10):
            self.assertEqual(sdk_providers.submit_bulk(target, "gemini-3.1-flash-lite", reqs, env=SDK_ENV), "batches/b1")
        uploaded = [json.loads(line) for line in api.seen[1][2].splitlines()]
        self.assertEqual([(u["key"], u["request"]["systemInstruction"]) for u in uploaded],
                         [("c1", {"parts": [{"text": "SYS"}]}), ("c2", {"parts": [{"text": "SYS"}]})])
        self.assertEqual(json.loads(api.seen[2][2]), {"batch": {"inputConfig": {"fileName": "files/in1"}}})
        polled = sdk_providers.poll_bulk(target, "batches/b1", env=SDK_ENV)
        self.assertEqual([(i.custom_id, i.reply.text, i.reply.tokens_in) for i in polled.items], [("c1", "OK", 4)])

    def test_case10_under_the_limit_sends_inline_requests(self) -> None:
        api = FakeAPI(self)
        api.replies.append((200, {}, {"name": "batches/b2", "metadata": {"state": "BATCH_STATE_PENDING"}}))
        reqs = [{"custom_id": "c1", "system": "SYS", "user": "U1", "max_tokens": 16, "temperature": 0}]
        sdk_providers.submit_bulk(sdk_lane("gemini", api.url), "gemini-3.1-flash-lite", reqs, env=SDK_ENV)
        [request] = json.loads(api.seen[0][2])["batch"]["inputConfig"]["requests"]["requests"]
        self.assertEqual(request["metadata"], {"key": "c1"})
        self.assertEqual(len(api.seen), 1)


if __name__ == "__main__":
    unittest.main()
