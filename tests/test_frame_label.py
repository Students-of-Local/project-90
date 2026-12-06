"""`p90 frame label`: the C2 case table, one test per row, with fake SDK clients and no network."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import shutil
import stat
import tempfile
import types
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest import mock

from p90.factory import sdk_providers
from p90.factory.lanes import load_lanes
from p90.factory.ledger import Ledger
from p90.factory.providers import ProviderError, Reply, call
from p90.factory.sdk_providers import BulkItem, BulkPoll
from p90 import frame, frame_label
from p90.frame import FrameError
from p90.frame_label import MAX_ATTEMPTS, LabelRun
from tests.test_factory_providers import FakeAPI
from tests.test_factory_providers import ENV as SDK_ENV
from tests.test_factory_router import CFG as ROUTER_CFG, CREDIT_A, CREDIT_A_KEY, CREDIT_B, CREDIT_B_KEY
from tests.test_factory_sdk import lane as sdk_lane
from tests.test_factory_sdk import message, needs

KEYS = {CREDIT_A_KEY: "sk-fake-credit-a-4567", "P90_CREDIT_BACKUP_KEY": "sk-fake-credit-bak-8901",
        CREDIT_B_KEY: "fake-credit-b-key-89ab"}
NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
SYSTEM = "RUBRIC-TEXT-" + "r" * 2988  # 3000 chars
RUBRIC_SHA = hashlib.sha256(SYSTEM.encode()).hexdigest()  # stands in for the committed RUBRIC.md blob hash
MODELS = {"haiku": "claude-haiku-5-5", "flashlite": "gemini-3.1-flash-lite"}
REFUSED = None  # in FakeBulk texts: a reply the provider marks as a refusal, with no text


def rows(n: int, labeler: str = "haiku", max_tokens: int = 400) -> list[dict]:
    return [{"custom_id": f"{labeler}-{i}", "labeler": labeler, "model": MODELS[labeler], "task_id": str(i),
             "temperature": 0, "max_tokens": max_tokens, "system": SYSTEM, "user": f"STATEMENT-TEXT-{i:05d}"}
            for i in range(1, n + 1)]


def label(i: int) -> str:
    return json.dumps({"task_id": str(i), "a": True, "b": True, "c": True, "in_frame": True, "reason": "ok"})


def cid_label(cid: str) -> str:
    return label(int(cid.split("-")[1]))


class FakeBulk:
    """Ends every batch on the first poll; `fail` maps custom_id to how many times it errors first.

    `texts` maps custom_id to reply texts sent, one per poll, before its valid label; REFUSED is a refusal.
    """

    def __init__(self, fail: dict | None = None, raise_on_submit: BaseException | None = None, ok_submits: int = 0,
                 texts: dict | None = None):
        self.fail, self.raise_on_submit, self.ok_submits = dict(fail or {}), raise_on_submit, ok_submits
        self.texts = {cid: list(queue) for cid, queue in (texts or {}).items()}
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
            elif self.texts.get(cid):
                text = self.texts[cid].pop(0)
                reply = Reply("", 1000, 0, 0, "r", refused=True) if text is REFUSED else Reply(text, 1000, 40, 0, "r")
                items.append(BulkItem(cid, reply))
            else:
                items.append(BulkItem(cid, Reply(cid_label(cid), 1000, 40, 0, "r")))
        return BulkPoll(True, {"succeeded": len(items)}, tuple(items))


class Runaway(BaseException):
    """Ends a loop that a broken rule would never leave; the runner does not catch it."""


class Gone(FakeBulk):
    """A batch id the provider does not know answers 404."""

    def poll_bulk(self, lane, batch_id, *, env):
        if batch_id not in self.batches:
            self.polls += 1
            if self.polls > 100:
                raise Runaway()
            raise ProviderError("client", "request refused (404)", status=404)
        return super().poll_bulk(lane, batch_id, env=env)


class LabelCase(unittest.TestCase):
    def setUp(self) -> None:
        self.dir = Path(tempfile.mkdtemp(dir=os.environ.get("TMPDIR")))
        self.addCleanup(shutil.rmtree, self.dir)
        patcher = mock.patch.dict(frame_label.LANES, {
            "haiku": (CREDIT_A,), "flashlite": (CREDIT_B,),
            "adjudicator": (CREDIT_A,), "recheck": (CREDIT_A,),
        })
        patcher.start()
        self.addCleanup(patcher.stop)
        self.cfg = replace(ROUTER_CFG, lanes={
            lid: replace(l, enabled=True, provider="gemini") if lid == CREDIT_A else l
            for lid, l in ROUTER_CFG.lanes.items()
        })
        self.ledger = Ledger(self.dir / "state", secrets=KEYS.values(), cfg=self.cfg)
        self.out: list[str] = []
        self.runs = self.dir / "runs"
        self.ingested: list[list[str]] = []

    def ingest(self, path: Path):
        self.ingested.append(path.read_text().splitlines())
        return len(self.ingested[-1]), 0, []

    def runner(self, data: list[dict], bulk: FakeBulk, labeler: str = "haiku", **kw) -> LabelRun:
        return LabelRun(labeler, data, runs_dir=self.runs, ledger=self.ledger, cfg=self.cfg, env=KEYS,
                        bulk=bulk, ingest=self.ingest, sleep=lambda s: None,
                        echo=self.out.append, **{"rubric": SYSTEM, "rubric_sha256": RUBRIC_SHA, "now": lambda: NOW, **kw})

    def results(self, labeler: str = "haiku") -> list[dict]:
        path = self.dir / "runs" / f"{labeler}.results.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()]

    def failed(self, labeler: str = "haiku") -> list[dict]:
        path = self.runs / f"{labeler}.failed.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []

    def errors(self, labeler: str = "haiku") -> dict:
        return json.loads((self.dir / "state" / "frame-label" / f"{labeler}.json").read_text())["errors"]

    def write(self, name: str, entries: list[dict]) -> None:
        """Write a runs file beside a state under this rubric: results with no state are void (v05)."""
        state = self.dir / "state" / "frame-label" / f"{name.split('.')[0]}.json"
        if not state.is_file():
            state.parent.mkdir(parents=True, exist_ok=True)
            state.write_text(json.dumps({"labeler": name.split(".")[0], "rubric_sha256": RUBRIC_SHA,
                                         "chunks": [], "errors": {}}))
        self.runs.mkdir(parents=True, exist_ok=True)
        (self.runs / name).write_text("".join(json.dumps(e) + "\n" for e in entries))

    def one_try(self, n: int = 1, **kw) -> FakeBulk:
        """A bulk client that collects `n` batches, then parks every later submit on a rate limit."""
        return FakeBulk(raise_on_submit=ProviderError("rate_limit", "slow"), ok_submits=n, **kw)

    def test_case01_dry_run_prints_ten_chunks_and_makes_no_call(self) -> None:
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(18838), bulk).dry_run(), 0)
        chunk_lines = [line for line in self.out if line.startswith("chunk ")]
        self.assertEqual(len(chunk_lines), 10)
        # ceil(20 / 3) + ceil(3000 / 3) = 1007 input tokens at $0.05/M plus 400 output at $0.25/M:
        # $0.00015035 a request ($0.3007 per 2000-row chunk, $2.8323 total for 18838 rows).
        self.assertTrue(chunk_lines[0].endswith("(2000) worst case $0.3007"), chunk_lines[0])
        self.assertIn("total worst case $2.8323", self.out[-1])
        self.assertEqual((bulk.submits, bulk.polls), ([], 0))
        self.assertFalse((self.dir / "state").exists())

    def test_case02_one_chunk_completes_ingests_and_settles(self) -> None:
        self.assertEqual(self.runner(rows(5), FakeBulk()).run(), 0)
        self.assertEqual([r["custom_id"] for r in self.results()], [f"haiku-{i}" for i in range(1, 6)])
        self.assertEqual(self.ingested, [[label(i) for i in range(1, 6)]])
        [row] = self.ledger.records()
        self.assertEqual((row["lane"], row["batch_id"], row["tokens_in"], row["tokens_out"]), (CREDIT_A, "batch-1", 5000, 200))
        self.assertAlmostEqual(row["cost_usd"], 5 * (1000 * 0.05 + 40 * 0.25) / 1e6)
        self.assertEqual(self.ledger.state()["holds"], {})

    def with_backup_lane(self):
        backup = replace(self.cfg.lanes[CREDIT_A], id="credit-backup", key_env="P90_CREDIT_BACKUP_KEY")
        self.cfg = replace(self.cfg, lanes={**self.cfg.lanes, "credit-backup": backup})
        return mock.patch.dict(frame_label.LANES, {"haiku": (CREDIT_A, "credit-backup")})

    def test_case03_budget_refusal_moves_to_next_lane(self) -> None:
        self.ledger.append(lane=CREDIT_A, model="claude-haiku-5-5", mode="batch", cost_usd=Decimal("189.95"))
        data = rows(1000, max_tokens=800)  # 1000 requests at $0.00030035 worst case: $0.30
        bulk = FakeBulk()
        with self.with_backup_lane():
            self.assertEqual(self.runner(data, bulk).run(), 0)
        self.assertEqual([lane for lane, _ in bulk.submits], ["credit-backup"])
        self.assertEqual(self.ledger.spent(CREDIT_A), Decimal("189.95"))

    def test_case04_flashlite_parks_when_credit_b_is_exhausted(self) -> None:
        self.ledger.mark_exhausted(CREDIT_B, "spend cap reached")
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(3, "flashlite"), bulk, "flashlite").run(), 3)
        self.assertIn(f"parked: {CREDIT_B} exhausted: spend cap reached", self.out)
        self.assertEqual(bulk.submits, [])

    def test_case05_kill_after_submit_never_resubmits_until_reconciled(self) -> None:
        with self.assertRaises(SystemExit):  # killed once the submit went out, before the batch id was saved
            self.runner(rows(6), FakeBulk(raise_on_submit=SystemExit(1)), chunk=3).run()
        [hold] = self.ledger.state()["holds"]
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(6), bulk, chunk=3).run(), 3)
        self.assertEqual(bulk.submits, [(CREDIT_A, ["haiku-4", "haiku-5", "haiku-6"])])
        self.assertTrue(any(f"p90 lanes reconcile {hold}" in line and "--attach 1=" in line for line in self.out))
        self.assertIn(hold, self.ledger.state()["holds"])
        self.ledger.reconcile(hold, "no batch landed", Decimal(0))  # the documented path when none landed
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(6), bulk, chunk=3).run(), 0)
        self.assertEqual(bulk.submits, [(CREDIT_A, ["haiku-1", "haiku-2", "haiku-3"])])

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

    def test_case08_the_last_allowed_failure_is_written_to_failed_jsonl(self) -> None:
        bulk = FakeBulk(fail={"haiku-3": MAX_ATTEMPTS})
        self.assertEqual(self.runner(rows(4), bulk).run(), 1)
        self.assertEqual(self.failed(), [{"custom_id": "haiku-3", "error": "errored", "attempts": MAX_ATTEMPTS}])
        self.assertIn("haiku: 3 of 4 labeled, 0 refused, 1 failed;", self.out[-1])
        self.assertEqual(self.ingested, [[label(i) for i in (1, 2, 4)]])

    def test_case11_state_file_is_private_and_written_atomically(self) -> None:
        self.runner(rows(2), FakeBulk()).run()
        path = self.dir / "state" / "frame-label" / "haiku.json"
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        before = path.read_bytes()
        run = self.runner(rows(2), FakeBulk())
        with mock.patch("os.fsync", side_effect=OSError("disk gone")), self.assertRaises(OSError):
            run.save({"labeler": "haiku", "rubric_sha256": RUBRIC_SHA, "chunks": [], "errors": {"x": "y" * 100000}})
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(sorted(p.name for p in path.parent.iterdir()), ["haiku.json", "haiku.lock"])

    def test_case12_output_has_no_prompt_text_and_no_key(self) -> None:
        leaky = ProviderError("rate_limit", f"refused for {KEYS[CREDIT_A_KEY]}")
        self.runner(rows(3), FakeBulk(raise_on_submit=leaky)).run()
        self.runner(rows(3), FakeBulk(fail={"haiku-1": 2})).run()
        self.assertTrue(any("[REDACTED]" in line for line in self.out), self.out)
        text = "\n".join(self.out)
        for secret in (*KEYS.values(), "RUBRIC-TEXT", "STATEMENT-TEXT"):
            self.assertNotIn(secret, text)

    def test_f1_cache_writes_settle_within_the_hold_and_under_the_stop(self) -> None:
        data = [{**row, "system": "R" * 4530, "user": "U" * 250} for row in rows(2000)]
        usage = types.SimpleNamespace(input_tokens=84, output_tokens=400, cache_creation_input_tokens=1510,
                                      cache_read_input_tokens=0, output_tokens_details=None)
        reply = sdk_providers._anthropic_reply(types.SimpleNamespace(
            usage=usage, content=[types.SimpleNamespace(type="text", text=cid_label("haiku-1"))], id="m"))
        run = self.runner(data, FakeBulk(), rubric="R" * 4530)
        anthropic_lane = ROUTER_CFG.lanes[CREDIT_A]
        hold = run.worst(anthropic_lane, [r["custom_id"] for r in data])
        settled = 2000 * self.cfg.cost(anthropic_lane, "claude-haiku-5-5", reply.tokens_in, reply.tokens_out, mode="batch", when=NOW)
        self.assertLessEqual(settled, hold)

    def test_f2_attach_refuses_a_batch_id_that_is_already_taken(self) -> None:
        with self.assertRaises(SystemExit):  # chunk 1 lands as batch-1; chunk 2 is killed mid-submit
            self.runner(rows(6), FakeBulk(raise_on_submit=SystemExit(1), ok_submits=1), chunk=3).run()
        self.ledger.append(lane=CREDIT_A, model="claude-haiku-5-5", mode="batch", cost_usd=Decimal(0), batch_id="old")
        holds = dict(self.ledger.state()["holds"])
        for taken in ("batch-1", "old"):
            bulk = FakeBulk()
            with self.subTest(taken), self.assertRaises(FrameError):
                self.runner(rows(6), bulk, chunk=3).run([f"2={taken}"])
            self.assertEqual((bulk.submits, self.ledger.state()["holds"]), ([], holds))

    def test_f2_a_billed_batch_without_some_custom_ids_keeps_the_hold(self) -> None:
        for labeler, keep in (("haiku", {"haiku-1", "haiku-2"}), ("flashlite", set())):
            class Short(FakeBulk):  # flashlite: Gemini inline responses whose metadata.key did not come back
                def poll_bulk(self, lane, batch_id, *, env):
                    return BulkPoll(True, {}, tuple(BulkItem(c if c in keep else "", Reply(cid_label(c), 1, 1))
                                                    for c in self.batches[batch_id]))

            with self.subTest(labeler):
                self.ledger = Ledger(self.dir / labeler, secrets=KEYS.values(), cfg=self.cfg)
                bulk = Short()
                self.assertEqual(self.runner(rows(3, labeler), bulk, labeler).run(), 3)
                self.assertEqual(len(self.ledger.state()["holds"]), 1)
                self.assertEqual(self.ledger.records(), [])
                self.assertTrue(any(line.startswith("held: chunk 1 batch batch-1 ended without") for line in self.out))
                self.assertEqual(self.runner(rows(3, labeler), Short(), labeler).run(), 3)  # rerun: never resubmitted
                self.assertEqual(len(bulk.submits), 1)

    def test_f3_a_second_run_of_one_labeler_exits_locked(self) -> None:
        bulk = FakeBulk()
        run = self.runner(rows(2), bulk)
        run.state_path.parent.mkdir(parents=True)
        fd = os.open(run.state_path.with_suffix(".lock"), os.O_RDWR | os.O_CREAT, 0o600)
        self.addCleanup(os.close, fd)
        fcntl.flock(fd, fcntl.LOCK_EX)
        self.assertEqual(run.run(), 3)
        self.assertIn("locked: another label run is active", self.out)
        self.assertEqual(bulk.submits, [])

    def test_f4_a_wrong_attach_id_can_be_replaced_or_reconciled(self) -> None:
        for fix in ("attach", "reconcile"):
            with self.subTest(fix):
                self.ledger = Ledger(self.dir / fix, secrets=KEYS.values(), cfg=self.cfg)
                self.runs = self.dir / fix / "runs"
                with self.assertRaises(SystemExit):
                    self.runner(rows(3), FakeBulk(raise_on_submit=SystemExit(1))).run()
                self.assertEqual(self.runner(rows(3), Gone()).run(["1=msgbatch_typo"]), 3)
                bulk = Gone()
                if fix == "attach":
                    bulk.batches["msgbatch_real"] = ["haiku-1", "haiku-2", "haiku-3"]
                    self.assertEqual(self.runner(rows(3), bulk).run(["1=msgbatch_real"]), 0)
                    self.assertEqual(bulk.submits, [])
                else:
                    [hold] = self.ledger.state()["holds"]
                    self.ledger.reconcile(hold, "no batch landed", Decimal(0))
                    self.assertEqual(self.runner(rows(3), bulk).run(), 0)
                    self.assertEqual(bulk.submits, [(CREDIT_A, ["haiku-1", "haiku-2", "haiku-3"])])

    def test_f5_prompts_built_from_another_rubric_are_refused(self) -> None:
        bulk = FakeBulk()
        with self.assertRaises(FrameError) as caught:
            self.runner(rows(2), bulk, rubric=SYSTEM + " changed").run()
        self.assertIn("FIX:", str(caught.exception))
        self.assertEqual((bulk.submits, self.ledger.state()["holds"]), ([], {}))

    def test_f6_an_exhausted_item_marks_the_lane_and_its_retry_goes_to_next_lane(self) -> None:
        class Broke(FakeBulk):
            def poll_bulk(self, lane, batch_id, *, env):
                first = len(self.batches) == 1
                return BulkPoll(True, {}, tuple(BulkItem(c, None, "exhausted") if first and c == "haiku-1"
                                                else BulkItem(c, Reply(cid_label(c), 1, 1)) for c in self.batches[batch_id]))

        bulk = Broke()
        with self.with_backup_lane():
            self.assertEqual(self.runner(rows(2), bulk).run(), 0)
        self.assertIn(CREDIT_A, self.ledger.state()["exhausted"])
        self.assertEqual(bulk.submits, [(CREDIT_A, ["haiku-1", "haiku-2"]), ("credit-backup", ["haiku-1"])])

    def test_f6_an_exhausted_submit_marks_the_lane_and_moves_on(self) -> None:
        class Refuses(FakeBulk):
            def submit_bulk(self, lane, model, requests, *, env):
                if lane.id == CREDIT_A:
                    self.submits.append((lane.id, [r["custom_id"] for r in requests]))
                    raise ProviderError("exhausted", "credit balance too low")
                return super().submit_bulk(lane, model, requests, env=env)

        bulk = Refuses()
        with self.with_backup_lane():
            self.assertEqual(self.runner(rows(2), bulk).run(), 0)
        self.assertIn(CREDIT_A, self.ledger.state()["exhausted"])
        self.assertEqual([lane for lane, _ in bulk.submits], [CREDIT_A, "credit-backup"])
        self.assertEqual(self.ledger.state()["holds"], {})

    def test_s01_every_request_carries_the_label_schema(self) -> None:
        class Keeps(FakeBulk):
            def submit_bulk(self, lane, model, requests, *, env):
                self.sent = [r.get("schema") for r in requests]
                return super().submit_bulk(lane, model, requests, env=env)

        bulk = Keeps()
        self.assertEqual(self.runner(rows(2), bulk).run(), 0)
        self.assertEqual(bulk.sent, [frame.LABEL_SCHEMA, frame.LABEL_SCHEMA])
        self.assertEqual(frame.LABEL_SCHEMA["required"], list(frame.LABEL_KEYS))
        self.assertFalse(frame.LABEL_SCHEMA["additionalProperties"])

    def test_f6_a_batch_that_never_ends_is_left_after_24_hours(self) -> None:
        class Slow(FakeBulk):
            def poll_bulk(self, lane, batch_id, *, env):
                self.polls += 1
                if self.polls > 100:
                    raise Runaway()
                return BulkPoll(False, {"processing": 2})

        clock = iter(NOW + timedelta(hours=h) for h in range(1000))
        bulk = Slow()
        self.assertEqual(self.runner(rows(2), bulk, now=lambda: next(clock)).run(), 3)
        self.assertIn('chunk 1 batch batch-1: {"processing": 2}', self.out)
        self.assertTrue(any(line.startswith("pending: chunk 1 batch batch-1") for line in self.out))
        self.assertEqual(len(self.ledger.state()["holds"]), 1)

    def test_f6_a_404_poll_gives_up_without_looping(self) -> None:
        bulk = Gone()
        bulk.submit_bulk = lambda lane, model, requests, *, env: "msgbatch_lost"
        self.assertEqual(self.runner(rows(2), bulk).run(), 3)
        self.assertEqual(bulk.polls, 1)
        self.assertEqual(len(self.ledger.state()["holds"]), 1)

    def test_f6_a_maybe_billed_submit_keeps_the_hold(self) -> None:
        bulk = FakeBulk(raise_on_submit=ProviderError("rate_limit", "lost", maybe_billed=True))
        self.assertEqual(self.runner(rows(2), bulk).run(), 3)
        self.assertEqual([lane for lane, _ in bulk.submits], [CREDIT_A])
        self.assertEqual(len(self.ledger.state()["holds"]), 1)

    def test_f6_an_unbilled_gemini_job_settles_at_zero_and_retries_once(self) -> None:
        class Failed(FakeBulk):
            def poll_bulk(self, lane, batch_id, *, env):
                if batch_id == "batch-1":
                    return BulkPoll(True, {}, billed=False)
                return super().poll_bulk(lane, batch_id, env=env)

        bulk = Failed()
        self.assertEqual(self.runner(rows(2, "flashlite"), bulk, "flashlite").run(), 0)
        self.assertEqual(self.ledger.records()[0]["cost_usd"], 0)
        self.assertEqual([ids for _, ids in bulk.submits], [["flashlite-1", "flashlite-2"]] * 2)

    def test_f7_a_hold_with_no_chunk_prints_how_to_clear_it(self) -> None:
        run = self.runner(rows(2), FakeBulk())
        key = hashlib.sha256("\n".join(["frame-label", "haiku", "haiku-1", "haiku-2"]).encode()).hexdigest()
        hold, _ = self.ledger.reserve(self.cfg.lanes[CREDIT_A], "claude-haiku-5-5", Decimal("0.01"), now=NOW,
                                      request_key=key)
        self.assertEqual(run.run(), 3)
        self.assertTrue(any(f"p90 lanes reconcile {hold} --reason" in line for line in self.out), self.out)

    def test_m1_a_gemini_job_ended_early_is_unbilled_only_when_it_finished_nothing(self) -> None:
        for state, stats, code, submits in (("JOB_STATE_CANCELLED", (3, 0), 3, 1), ("JOB_STATE_EXPIRED", None, 3, 1),
                                            ("JOB_STATE_FAILED", (0, 0), 0, 2)):
            with self.subTest(state):
                self.ledger = Ledger(self.dir / state, secrets=KEYS.values(), cfg=self.cfg)
                self.runs = self.dir / state / "runs"
                job = types.SimpleNamespace(state=types.SimpleNamespace(name=state), dest=None, completion_stats=stats
                                            and types.SimpleNamespace(successful_count=stats[0], failed_count=stats[1]))
                client = types.SimpleNamespace(batches=types.SimpleNamespace(get=lambda name, job=job: job))

                class Ended(FakeBulk):  # the real poll_bulk on a job the provider ended early
                    def poll_bulk(self, lane, batch_id, *, env):
                        if batch_id != "batch-1":
                            return super().poll_bulk(lane, batch_id, env=env)
                        with mock.patch.object(sdk_providers, "_gemini_client", lambda lane, env: client), \
                                mock.patch.object(sdk_providers, "_gemini_guard", lambda lane, request: request()):
                            return sdk_providers.poll_bulk(lane, batch_id, env=env)

                bulk = Ended()
                self.assertEqual(self.runner(rows(3, "flashlite"), bulk, "flashlite").run(), code)
                self.assertEqual(len(bulk.submits), submits)
                holds = list(self.ledger.state()["holds"])  # a kept hold prints how to clear it
                self.assertEqual([h for h in holds if any(f"p90 lanes reconcile {h}" in s for s in self.out)], holds)
                self.assertEqual(len(holds), 1 if code else 0)

    def test_l1_a_stop_around_the_settle_settles_once_and_keeps_the_retry_count(self) -> None:
        for settled in (False, True):
            with self.subTest(settled=settled):
                self.ledger = Ledger(self.dir / str(settled), secrets=KEYS.values(), cfg=self.cfg)
                self.runs = self.dir / str(settled) / "runs"
                real = self.ledger.settle

                def stop(*args, **kw):  # the run stops just before, or just after, the ledger settles
                    raise SystemExit(settled and real(*args, **kw))

                with mock.patch.object(self.ledger, "settle", stop), self.assertRaises(SystemExit):
                    self.runner(rows(3), FakeBulk(fail={"haiku-2": 1})).run()
                bulk = FakeBulk(fail={"haiku-2": MAX_ATTEMPTS - 1})
                bulk.submits.append(("an earlier run", []))  # so this run's batches are batch-2 on
                self.assertEqual(self.runner(rows(3), bulk).run(), 1)  # the last retry is haiku-2's last failure
                self.assertEqual(bulk.submits[1:], [(CREDIT_A, ["haiku-2"])] * (MAX_ATTEMPTS - 1))
                self.assertEqual([r["batch_id"] for r in self.ledger.records()],
                                 [f"batch-{i}" for i in range(1, MAX_ATTEMPTS + 1)])
                self.assertEqual(self.failed(), [{"custom_id": "haiku-2", "error": "errored", "attempts": MAX_ATTEMPTS}])

    def test_l2_attach_refuses_a_submitted_chunk_whose_poll_did_not_404(self) -> None:
        killed = FakeBulk()
        killed.poll_bulk = mock.Mock(side_effect=SystemExit(1))
        with self.assertRaises(SystemExit):
            self.runner(rows(2), killed).run()
        bulk = FakeBulk()
        with self.assertRaises(FrameError) as caught:
            self.runner(rows(2), bulk).run(["1=msgbatch_other"])
        self.assertIn("FIX: --attach 1=msgbatch_other", str(caught.exception))
        self.assertEqual(bulk.submits, [])

    # Retry replies that fail the label schema: one test per row of the case table.

    def test_r01_a_valid_reply_is_a_result(self) -> None:
        self.assertEqual(self.runner(rows(2), FakeBulk()).run(), 0)
        self.assertEqual([r["custom_id"] for r in self.results()], ["haiku-1", "haiku-2"])
        self.assertEqual(self.errors(), {})
        self.assertTrue(any(line.startswith("chunk 1: 2 labeled, 0 errored, $") and "invalid" not in line
                            for line in self.out), self.out)

    def assert_invalid_once(self, text: str) -> None:
        self.assertEqual(self.runner(rows(2), self.one_try(texts={"haiku-1": [text]})).run(), 3)
        self.assertEqual([r["custom_id"] for r in self.results()], ["haiku-2"])
        self.assertEqual(self.errors(), {"haiku-1": {"kind": "invalid", "n": 1, "refused": 0}})
        self.assertEqual(self.failed(), [])

    def test_r02_a_reason_over_300_chars_is_invalid(self) -> None:
        self.assert_invalid_once(json.dumps({**json.loads(label(1)), "reason": "x" * 301}))
        self.assertTrue(any(line.startswith("chunk 1: 1 labeled, 1 errored, $") and line.endswith(" (1 invalid)")
                            for line in self.out), self.out)

    def test_r03_a_reply_missing_its_closing_brace_is_invalid(self) -> None:
        self.assert_invalid_once(label(1)[:-1])

    def test_r04_a_reply_naming_another_requested_task_is_invalid(self) -> None:
        self.assert_invalid_once(label(2))

    def test_r05_a_reply_with_an_extra_field_is_invalid(self) -> None:
        self.assert_invalid_once(json.dumps({**json.loads(label(1)), "note": "extra"}))

    def test_r06_invalid_three_times_stays_queued(self) -> None:
        bad = label(1)[:-1]
        self.assertEqual(self.runner(rows(1), self.one_try(3, texts={"haiku-1": [bad] * 3})).run(), 3)
        self.assertEqual(self.errors(), {"haiku-1": {"kind": "invalid", "n": 3, "refused": 0}})
        self.assertEqual(self.failed(), [])

    def test_r07_invalid_max_attempts_times_is_final(self) -> None:
        self.assertEqual(MAX_ATTEMPTS, 12)
        bulk = FakeBulk(texts={"haiku-1": [label(1)[:-1]] * MAX_ATTEMPTS})
        self.assertEqual(self.runner(rows(2), bulk).run(), 1)
        self.assertEqual(self.failed(), [{"custom_id": "haiku-1", "error": "invalid", "attempts": MAX_ATTEMPTS}])
        self.assertEqual(self.errors(), {})
        self.assertEqual(len(bulk.submits), MAX_ATTEMPTS)
        self.assertEqual(self.ingested, [[label(2)]])

    def test_r08_a_legacy_string_error_counts_as_one_attempt(self) -> None:
        state = self.dir / "state" / "frame-label" / "haiku.json"
        state.parent.mkdir(parents=True)
        state.write_text(json.dumps({"labeler": "haiku", "rubric_sha256": RUBRIC_SHA, "chunks": [], "errors": {"haiku-1": "empty"}}))
        self.assertEqual(self.runner(rows(1), self.one_try(texts={"haiku-1": [" \n"]})).run(), 3)
        self.assertEqual(self.errors(), {"haiku-1": {"kind": "empty", "n": 2, "refused": 0}})
        self.assertEqual(self.failed(), [])

    def test_r09_an_invalid_stored_result_is_requeued_and_resent(self) -> None:
        self.write("haiku.results.jsonl", [{"custom_id": "haiku-1", "task_id": "1", "text": label(1)},
                                           {"custom_id": "haiku-2", "task_id": "2", "text": label(2)[:-1]}])
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(2), bulk).run(), 0)
        self.assertEqual(bulk.submits, [(CREDIT_A, ["haiku-2"])])
        self.assertEqual(self.ingested, [[label(1), label(2)]])
        self.assertEqual(self.errors(), {})

    def test_r10_a_failed_entry_without_attempts_is_requeued_at_two(self) -> None:
        self.write("haiku.results.jsonl", [{"custom_id": "haiku-1", "task_id": "1", "text": label(1)}])
        self.write("haiku.failed.jsonl", [{"custom_id": "haiku-2", "error": "empty"}])
        self.assertEqual(self.runner(rows(2), FakeBulk()).load()["errors"], {"haiku-2": {"kind": "empty", "n": 2, "refused": 0}})
        self.assertEqual((self.errors(), self.failed()), ({"haiku-2": {"kind": "empty", "n": 2, "refused": 0}}, []))
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(2), bulk).run(), 0)
        self.assertEqual(bulk.submits, [(CREDIT_A, ["haiku-2"])])
        self.assertEqual(self.ingested, [[label(1), label(2)]])

    def test_r11_a_second_load_changes_nothing(self) -> None:
        self.write("haiku.results.jsonl", [{"custom_id": "haiku-1", "task_id": "1", "text": label(1)},
                                           {"custom_id": "haiku-2", "task_id": "2", "text": label(3)}])
        self.write("haiku.failed.jsonl", [{"custom_id": "haiku-3", "error": "errored"}])
        first = self.runner(rows(3), FakeBulk()).load()
        self.assertEqual(first["errors"], {"haiku-2": {"kind": "invalid", "n": 1, "refused": 0}, "haiku-3": {"kind": "errored", "n": 2, "refused": 0}})
        paths = [self.runs / "haiku.results.jsonl", self.runs / "haiku.failed.jsonl",
                 self.dir / "state" / "frame-label" / "haiku.json"]
        before = [path.read_bytes() for path in paths]
        with mock.patch("p90.frame_label.write_atomic") as written:
            self.assertEqual(self.runner(rows(3), FakeBulk()).load(), first)
        written.assert_not_called()
        self.assertEqual([path.read_bytes() for path in paths], before)

    def test_r12_invalid_once_then_valid_stores_one_label(self) -> None:
        bulk = FakeBulk(texts={"haiku-1": ['{"task_id": "1"']})
        self.assertEqual(self.runner(rows(1), bulk).run(), 0)
        self.assertEqual(self.results(), [{"custom_id": "haiku-1", "task_id": "1", "text": label(1)}])
        self.assertEqual(self.ingested, [[label(1)]])
        self.assertEqual(len(bulk.submits), 2)
        self.assertEqual(self.errors(), {})


    def test_r13_a_dry_run_counts_what_the_migration_requeues(self) -> None:
        self.write("haiku.results.jsonl", [{"custom_id": "haiku-1", "task_id": "1", "text": label(1)},
                                           {"custom_id": "haiku-2", "task_id": "2", "text": label(2)[:-1]}])
        self.write("haiku.failed.jsonl", [{"custom_id": "haiku-3", "error": "empty"}])
        before = [(self.runs / n).read_bytes() for n in ("haiku.results.jsonl", "haiku.failed.jsonl")]
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(3), bulk).dry_run(), 0)
        self.assertTrue(self.out[0].startswith("haiku: 2 of 3 requests in 1 chunks"), self.out)
        self.assertEqual((bulk.submits, bulk.polls), ([], 0))
        self.assertEqual([(self.runs / n).read_bytes() for n in ("haiku.results.jsonl", "haiku.failed.jsonl")], before)

    def test_r14_a_reason_with_a_unicode_line_break_is_invalid(self) -> None:
        for brk in ("\u2028", "\u2029", "\x85"):
            with self.subTest(hex(ord(brk))):
                self.setUp()
                self.assert_invalid_once(json.dumps({**json.loads(label(1)), "reason": f"ok{brk}more"}, ensure_ascii=False))

    def test_r15_a_held_batch_keeps_only_valid_replies(self) -> None:
        class Short(FakeBulk):  # billed, haiku-3 missing, haiku-2 answered with a broken label
            def poll_bulk(self, lane, batch_id, *, env):
                text = {"haiku-1": cid_label("haiku-1"), "haiku-2": cid_label("haiku-2")[:-1]}
                return BulkPoll(True, {}, tuple(BulkItem(c, Reply(text[c], 1, 1)) for c in text))

        self.assertEqual(self.runner(rows(3), Short()).run(), 3)
        self.assertEqual([r["custom_id"] for r in self.results()], ["haiku-1"])

    def test_r16_requeuing_only_invalid_results_saves_their_attempts(self) -> None:
        self.write("haiku.results.jsonl", [{"custom_id": "haiku-1", "task_id": "1", "text": label(1)[:-1]}])
        self.runner(rows(1), FakeBulk()).load()
        self.assertEqual(self.errors(), {"haiku-1": {"kind": "invalid", "n": 1, "refused": 0}})
        self.assertFalse((self.runs / "haiku.results.jsonl").read_text().strip())

    def test_r17_an_open_chunk_is_left_to_absorb(self) -> None:
        state = self.dir / "state" / "frame-label" / "haiku.json"
        state.parent.mkdir(parents=True)
        chunk = {"n": 1, "first": "haiku-1", "last": "haiku-1", "count": 1, "ids": ["haiku-1"],
                 "status": "submitted", "lane": CREDIT_A, "batch_id": "batch-9", "hold": "h-1"}
        state.write_text(json.dumps({"labeler": "haiku", "rubric_sha256": RUBRIC_SHA, "chunks": [chunk], "errors": {}}))
        self.write("haiku.results.jsonl", [{"custom_id": "haiku-1", "task_id": "1", "text": label(1)[:-1]}])
        self.assertEqual(self.runner(rows(1), FakeBulk()).load()["errors"], {})
        self.assertEqual([r["custom_id"] for r in self.results()], ["haiku-1"])


    def test_r18_a_failure_under_a_lower_cap_is_resent_with_its_count(self) -> None:
        self.write("haiku.results.jsonl", [{"custom_id": "haiku-1", "task_id": "1", "text": label(1)}])
        self.write("haiku.failed.jsonl", [{"custom_id": "haiku-2", "error": "invalid", "attempts": 4},
                                          {"custom_id": "haiku-3", "error": "invalid", "attempts": MAX_ATTEMPTS}])
        self.assertEqual(self.runner(rows(3), FakeBulk()).load()["errors"], {"haiku-2": {"kind": "invalid", "n": 4, "refused": 0}})
        self.assertEqual([f["custom_id"] for f in self.failed()], ["haiku-3"])
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(3), bulk).run(), 1)  # haiku-3 stays final
        self.assertEqual(bulk.submits, [(CREDIT_A, ["haiku-2"])])

    # Refusals: rows C4 to C8 of the refusal case table.

    def test_c04_refused_on_every_try_stores_a_refusal_record(self) -> None:
        bulk = FakeBulk(texts={"haiku-1": [REFUSED] * MAX_ATTEMPTS})
        self.assertEqual(self.runner(rows(2), bulk).run(), 0)
        record = json.dumps({"task_id": "1", "refused": MAX_ATTEMPTS, "tries": MAX_ATTEMPTS})
        self.assertEqual(self.ingested, [[record, label(2)]])
        self.assertEqual((self.failed(), self.errors()), ([], {}))
        self.assertTrue(any(line.startswith("chunk 12: 0 labeled, 1 errored, $") and line.endswith(" (1 refused)")
                            for line in self.out), self.out)
        self.assertIn("haiku: 1 of 2 labeled, 1 refused, 0 failed;", self.out[-1])
        self.assertEqual(len(bulk.submits), MAX_ATTEMPTS)
        again = FakeBulk()  # a stored refusal record is a result: never requeued or resent
        self.assertEqual(self.runner(rows(2), again).run(), 0)
        self.assertEqual((again.submits, self.ingested[-1]), ([], [record, label(2)]))

    def test_c05_refusals_then_a_valid_label_store_the_label(self) -> None:
        bulk = FakeBulk(texts={"haiku-1": [REFUSED] * (MAX_ATTEMPTS - 1)})
        self.assertEqual(self.runner(rows(1), bulk).run(), 0)
        self.assertEqual(self.ingested, [[label(1)]])
        self.assertEqual((self.failed(), self.errors(), len(bulk.submits)), ([], {}, MAX_ATTEMPTS))

    def test_c06_invalid_on_every_try_with_no_refusal_goes_to_failed_jsonl(self) -> None:
        bad = [label(1)[:-1]] * MAX_ATTEMPTS
        self.assertEqual(self.runner(rows(1), self.one_try(MAX_ATTEMPTS - 1, texts={"haiku-1": list(bad)})).run(), 3)
        self.assertEqual(self.errors(), {"haiku-1": {"kind": "invalid", "n": MAX_ATTEMPTS - 1, "refused": 0}})
        self.assertEqual(self.runner(rows(1), FakeBulk(texts={"haiku-1": bad[:1]})).run(), 1)
        self.assertEqual(self.failed(), [{"custom_id": "haiku-1", "error": "invalid", "attempts": MAX_ATTEMPTS}])
        self.assertEqual((self.errors(), self.ingested), ({}, []))

    def test_c07_mixed_invalid_and_refused_tries_store_the_refusal_count(self) -> None:
        bulk = FakeBulk(texts={"haiku-1": [label(1)[:-1]] * 5 + [REFUSED] * 7})
        self.assertEqual(self.runner(rows(1), bulk).run(), 0)
        self.assertEqual(self.ingested, [[json.dumps({"task_id": "1", "refused": 7, "tries": MAX_ATTEMPTS})]])
        self.assertEqual(self.failed(), [])

    # The state file names the rubric it was made under: a state from another RUBRIC.md is void.

    def state(self) -> dict:
        return json.loads((self.dir / "state" / "frame-label" / "haiku.json").read_text())

    def assert_void(self, state: dict) -> None:
        path = self.dir / "state" / "frame-label" / "haiku.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(state))
        for call in ("run", "dry_run"):
            bulk = FakeBulk()
            with self.subTest(call), self.assertRaises(FrameError) as caught:
                getattr(self.runner(rows(1), bulk), call)()
            self.assertEqual(str(caught.exception), f"FIX: {path} was made under another RUBRIC.md; its results are "
                                                    "void. Move runs/frame/haiku.* and that state file aside, then label again")
            self.assertEqual(bulk.submits, [])

    def test_v01_a_state_without_a_rubric_hash_is_void(self) -> None:
        self.assert_void({"labeler": "haiku", "chunks": [], "errors": {}})

    def test_v02_a_state_made_under_another_rubric_is_void(self) -> None:
        self.assert_void({"labeler": "haiku", "rubric_sha256": "0" * 64, "chunks": [], "errors": {}})

    def test_v03_a_new_run_records_the_rubric_hash(self) -> None:
        self.assertEqual(self.runner(rows(1), FakeBulk()).run(), 0)
        self.assertEqual(self.state()["rubric_sha256"], RUBRIC_SHA)
        self.assertEqual(self.runner(rows(1), FakeBulk()).run(), 0)  # and the next run accepts it

    def test_v05_results_with_no_state_file_are_void(self) -> None:
        self.runs.mkdir(parents=True)
        for name in ("haiku.results.jsonl", "haiku.failed.jsonl"):
            (self.runs / name).write_text(json.dumps({"custom_id": "haiku-1", "error": "invalid", "attempts": 2}) + "\n")
            for call in ("run", "dry_run"):
                bulk = FakeBulk()
                with self.subTest(name, call=call), self.assertRaises(FrameError) as caught:
                    getattr(self.runner(rows(1), bulk), call)()
                self.assertIn("with no state file", str(caught.exception))
                self.assertEqual((bulk.submits, self.ingested), ([], []))
            (self.runs / name).unlink()

    def test_v06_a_void_state_with_an_open_chunk_names_its_hold(self) -> None:
        chunk = {"n": 0, "ids": ["haiku-1"], "lane": CREDIT_A, "hold": "h-7", "batch_id": "b", "status": "submitted"}
        path = self.dir / "state" / "frame-label" / "haiku.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"labeler": "haiku", "rubric_sha256": "0" * 64, "chunks": [chunk], "errors": {}}))
        with self.assertRaises(FrameError) as caught:
            self.runner(rows(1), FakeBulk()).run()
        self.assertTrue(str(caught.exception).endswith("; first settle open hold h-7 with `p90 lanes reconcile h-7`"))

    def test_removed_lane_open_chunk_is_held_not_keyerror(self) -> None:
        for removed in ("claude-1", "claude-2", "gemini-1"):
            with self.subTest(removed):
                self.ledger = Ledger(self.dir / f"removed-{removed}", secrets=KEYS.values(), cfg=self.cfg)
                self.runs = self.dir / f"removed-{removed}" / "runs"
                self.out = []
                path = self.ledger.directory / "frame-label" / "haiku.json"
                path.parent.mkdir(parents=True)
                self.ledger._write_state({"exhausted": {}, "parked": {}, "holds": {
                    "h-old": {"lane": removed, "model": "claude-haiku-5-5", "usd": "0.01", "ts": NOW.isoformat()},
                }})
                chunk = {"n": 1, "first": "haiku-1", "last": "haiku-1", "count": 1, "ids": ["haiku-1"],
                         "status": "submitted", "lane": removed, "batch_id": "msgbatch_old", "hold": "h-old"}
                path.write_text(json.dumps({"labeler": "haiku", "rubric_sha256": RUBRIC_SHA, "chunks": [chunk], "errors": {}}))
                bulk = FakeBulk()
                self.assertEqual(self.runner(rows(1), bulk).run(), 3)
                self.assertEqual(bulk.submits, [])
                self.assertTrue(any(f"removed lane {removed}" in line and "p90 lanes reconcile h-old" in line for line in self.out), self.out)
                chunk["status"] = "submitting"
                path.write_text(json.dumps({"labeler": "haiku", "rubric_sha256": RUBRIC_SHA, "chunks": [chunk], "errors": {}}))
                with self.assertRaisesRegex(FrameError, f"lane {removed} was removed"):
                    self.runner(rows(1), FakeBulk()).run(["1=msgbatch_new"])

    def test_v04_a_dry_run_on_a_fresh_state_still_works(self) -> None:
        bulk = FakeBulk()
        self.assertEqual(self.runner(rows(2), bulk).dry_run(), 0)
        self.assertTrue(self.out[0].startswith("haiku: 2 of 2 requests in 1 chunks"), self.out)
        self.assertEqual((bulk.submits, (self.dir / "state").exists()), ([], False))

    def test_c08_an_errors_entry_without_a_refusal_count_counts_zero(self) -> None:
        state = self.dir / "state" / "frame-label" / "haiku.json"
        state.parent.mkdir(parents=True)
        state.write_text(json.dumps({"labeler": "haiku", "rubric_sha256": RUBRIC_SHA, "chunks": [],
                                     "errors": {"haiku-1": {"kind": "invalid", "n": MAX_ATTEMPTS - 1}}}))
        self.assertEqual(self.runner(rows(1), FakeBulk(texts={"haiku-1": [REFUSED]})).run(), 0)
        self.assertEqual(self.ingested, [[json.dumps({"task_id": "1", "refused": 1, "tries": MAX_ATTEMPTS})]])


class RemovedFrameLabelLanesCase(unittest.TestCase):
    def test_default_frame_label_lanes_are_empty_and_park_cleanly(self) -> None:
        self.assertEqual(frame_label.LANES, {"haiku": (), "flashlite": (), "adjudicator": (), "recheck": ()})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = load_lanes()
            ledger = Ledger(root / "state", cfg=cfg)
            out: list[str] = []
            bulk = FakeBulk()
            with self.assertRaisesRegex(FrameError, "has no enabled lane"):
                LabelRun("haiku", rows(1), runs_dir=root / "runs", ledger=ledger, cfg=cfg, env={},
                         bulk=bulk, ingest=lambda p: (0, 0, []), lane="claude-2",
                         rubric=SYSTEM, rubric_sha256=RUBRIC_SHA, now=lambda: NOW, sleep=lambda s: None, echo=out.append)
            run = LabelRun("haiku", rows(1), runs_dir=root / "runs", ledger=ledger, cfg=cfg, env={},
                           bulk=bulk, ingest=lambda p: (0, 0, []),
                           rubric=SYSTEM, rubric_sha256=RUBRIC_SHA, now=lambda: NOW, sleep=lambda s: None, echo=out.append)
            with self.assertRaisesRegex(FrameError, "has no enabled lane"):
                run.dry_run()
            self.assertEqual(run.run(), 3)
            self.assertIn("parked: haiku has no enabled lane", out)
            self.assertEqual(bulk.submits, [])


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
                        "type": "invalid_request_error", "message": "Your credit balance is too low"}}}},
                    {"custom_id": "c3", "result": {"type": "succeeded", "message": {
                        **message(), "content": [], "stop_reason": "refusal"}}}]
        api.replies += [(200, {}, batch), (200, {}, batch), (200, {}, batch),
                        (200, {"content-type": "application/x-jsonl"}, "".join(json.dumps(r) + "\n" for r in rows_out))]
        reqs = [{"custom_id": f"c{i}", "system": "SYS", "user": f"U{i}", "max_tokens": 16, "temperature": 0} for i in (1, 2, 3)]
        reqs[0]["schema"] = {"type": "object"}
        self.assertEqual(sdk_providers.submit_bulk(target, "claude-haiku-5-5", reqs, env=SDK_ENV), "msgbatch_1")
        self.assertEqual(len(api.seen), 1)
        path, _, body = api.seen[0]
        sent = json.loads(body)["requests"]
        self.assertTrue(path.endswith("/v1/messages/batches"), path)
        self.assertEqual([r["custom_id"] for r in sent], ["c1", "c2", "c3"])
        for r in sent:
            self.assertEqual(r["params"]["system"], [{"type": "text", "text": "SYS", "cache_control": {"type": "ephemeral"}}])
            self.assertNotIn("temperature", r["params"])
            self.assertEqual((r["params"]["thinking"], r["params"]["max_tokens"]), ({"type": "disabled"}, 16))
        self.assertEqual(sent[0]["params"]["output_config"],
                         {"format": {"type": "json_schema", "schema": {"type": "object"}}})
        self.assertNotIn("output_config", sent[1]["params"])
        polled = sdk_providers.poll_bulk(target, "msgbatch_1", env=SDK_ENV)
        self.assertEqual([(i.custom_id, i.reply.text if i.reply else None, i.reply.refused if i.reply else None, i.error)
                          for i in polled.items],
                         [("c1", "OK", False, ""), ("c2", None, None, "exhausted"), ("c3", "", True, "")])

    def test_c01_a_claude_refusal_is_marked_refused_with_no_text(self) -> None:
        api = FakeAPI(self)
        api.replies += [(200, {}, {**message(), "content": [], "stop_reason": "refusal"}), (200, {}, message())]
        target = sdk_lane("anthropic", api.url)
        refused = call(target, "claude-haiku-5-5", "hi", output_cap=16, thinking=0, env=SDK_ENV)
        self.assertEqual((refused.refused, refused.text), (True, ""))
        answered = call(target, "claude-haiku-5-5", "hi", output_cap=16, thinking=0, env=SDK_ENV)
        self.assertEqual((answered.refused, answered.text), (False, "OK"))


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

    def test_f6_inline_poll_keeps_keys_and_a_failed_job_with_no_counts_stays_billed(self) -> None:
        api = FakeAPI(self)
        target = sdk_lane("gemini", api.url)
        response = {"candidates": [{"content": {"parts": [{"text": "OK"}]}}],
                    "usageMetadata": {"promptTokenCount": 4, "candidatesTokenCount": 2}}
        inline = {"inlinedResponses": {"inlinedResponses": [
            {"response": response, "metadata": {"key": "c1"}}, {"response": response},
            {"error": {"code": 429, "message": "monthly spending cap reached"}, "metadata": {"key": "c3"}}]}}
        api.replies += [
            (200, {}, {"name": "batches/b1", "metadata": {"state": "BATCH_STATE_RUNNING"}}),
            (200, {}, {"name": "batches/b1", "metadata": {"state": "BATCH_STATE_SUCCEEDED", "output": inline}}),
            (200, {}, {"name": "batches/b1", "metadata": {"state": "BATCH_STATE_FAILED"}}),
        ]
        self.assertFalse(sdk_providers.poll_bulk(target, "batches/b1", env=SDK_ENV).done)
        polled = sdk_providers.poll_bulk(target, "batches/b1", env=SDK_ENV)
        self.assertEqual([(i.custom_id, i.reply.text if i.reply else None, i.error) for i in polled.items],
                         [("c1", "OK", ""), ("", "OK", ""), ("c3", None, "exhausted")])
        failed = sdk_providers.poll_bulk(target, "batches/b1", env=SDK_ENV)  # the SDK maps no counts here
        self.assertEqual((failed.done, failed.billed, failed.items), (True, True, ()))

    def refused(self, responses: list[dict]) -> dict[str, list[bool]]:
        """Reply.refused for each response, through the inline and the file poll paths."""
        usage = {"promptTokenCount": 4, "candidatesTokenCount": 0}
        rows = [{"response": {**r, "usageMetadata": usage}, "metadata": {"key": f"c{i}"}} for i, r in enumerate(responses)]
        api = FakeAPI(self)
        target = sdk_lane("gemini", api.url)
        ended = {"name": "batches/b1", "metadata": {"state": "BATCH_STATE_SUCCEEDED"}}
        api.replies += [
            (200, {}, {**ended, "metadata": {**ended["metadata"], "output": {"inlinedResponses": {"inlinedResponses": rows}}}}),
            (200, {}, {**ended, "metadata": {**ended["metadata"], "output": {"responsesFile": "files/out1"}}}),
            (200, {"content-type": "application/octet-stream"},
             "".join(json.dumps({"key": r["metadata"]["key"], "response": r["response"]}) + "\n" for r in rows)),
        ]
        return {path: [item.reply.refused for item in sdk_providers.poll_bulk(target, "batches/b1", env=SDK_ENV).items]
                for path in ("inline", "file")}

    def test_c02_a_gemini_safety_stop_or_blocked_prompt_is_a_refusal(self) -> None:
        responses = [{"candidates": [{"finishReason": reason}]} for reason in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII")]
        responses.append({"promptFeedback": {"blockReason": "PROHIBITED_CONTENT"}})
        self.assertEqual(self.refused(responses), {"inline": [True] * 5, "file": [True] * 5})

    def test_c03_a_gemini_reply_that_stopped_normally_is_not_a_refusal(self) -> None:
        stop = {"candidates": [{"content": {"parts": [{"text": "OK"}]}, "finishReason": "STOP"}]}
        self.assertEqual(self.refused([stop, {**stop, "candidates": [{"finishReason": "MAX_TOKENS"}]}]),
                         {"inline": [False, False], "file": [False, False]})


if __name__ == "__main__":
    unittest.main()
