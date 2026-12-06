"""`p90 frame label`: label every statement for one labeler in bulk batches, resumably.

Each chunk reserves its worst case in the factory ledger and is written to the state file
before its submit goes out, then is settled with the provider's usage once collected. A chunk
whose submit may have landed keeps its hold and its custom_ids until it is collected or
reconciled by hand, so no custom_id is bought twice. Output names custom_id ranges and counts,
never prompt text or a key.

A reply counts as a result only when it is one valid label for the task it was asked about, the
same check ingest applies. An empty, missing, errored, invalid or refused reply is resent until it
has failed MAX_ATTEMPTS times in all. Then, when at least one try was a refusal, a refusal record
is stored as its result and ingested like a label; otherwise it is written to failed.jsonl.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import math
import os
import random
import re
import time
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from p90 import frame
from p90.frame import MAX_ATTEMPTS

# claude-2 and gemini-1 were removed from the factory (owner, 2026-12-05); no labeler lane is enabled.
LANES: dict[str, tuple[str, ...]] = {
    "haiku": (), "flashlite": (),
    "adjudicator": (), "recheck": (),
}
CHUNK = 2000
POLL_SECONDS, POLL_JITTER = 60, 15
MAX_WAIT = timedelta(hours=24)
RETRY_POLL = ("rate_limit", "server", "network", "timeout")
RELEASED_ON = ("exhausted", "client", "rate_limit", "usage_limit")  # refused before any work was done
FAMILY = "frame-label"
PARKED = 3


class Stop(Exception):
    """No allowed lane can take the next chunk now; the state is saved for a rerun."""


def write_atomic(path: Path, text: str) -> None:
    """Temp file, fsync, rename: a crash leaves the old file or the new one, never a partial one."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def jsonl(rows) -> str:
    return "".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows)


def span(ids: list[str]) -> str:
    return f"{ids[0]}..{ids[-1]} ({len(ids)})"


def one_line(text: str) -> str:
    """A reply as one labels.jsonl line: the exact text finish() hands to ingest."""
    return re.sub(r"[\r\n]+", " ", text.strip())


def attempts(error) -> int:
    """Failures recorded so far for an errors entry; a legacy plain-string entry counts as one."""
    if error is None:
        return 0
    return error["n"] if isinstance(error, dict) else 1


def refusals(error) -> int:
    """Refusals recorded so far for an errors entry; 0 for an entry written before refusals were counted."""
    return error.get("refused", 0) if isinstance(error, dict) else 0


def is_record(text: str) -> bool:
    """True when a stored result is a refusal record rather than a label."""
    try:
        obj = json.loads(one_line(text))
    except (ValueError, RecursionError):
        return False
    return isinstance(obj, dict) and frame.is_refusal(obj)


class LabelRun:
    def __init__(
        self, labeler: str, rows: list[dict], *, runs_dir: Path, ledger, cfg, env: Mapping[str, str], bulk,
        ingest: Callable[[Path], tuple[int, int, list[str]]], chunk: int = CHUNK, lane: str | None = None,
        rubric: str, rubric_sha256: str, now: Callable[[], datetime] = lambda: datetime.now(timezone.utc), sleep=time.sleep, echo=print,
    ):
        self.model = frame.LABELERS[labeler]
        if any(row["model"] != self.model for row in rows):
            raise frame.FrameError(f"FIX: every {labeler} request must use {self.model}; regenerate the prompts")
        if any(row["system"] != rubric for row in rows):
            raise frame.FrameError(f"FIX: runs/frame/{labeler}.prompts.jsonl was built from another rubric than the "
                                   f"committed one; delete it so `p90 frame label` rebuilds it")
        if chunk < 1:
            raise frame.FrameError("FIX: --chunk must be 1 or more")
        if lane is not None and lane not in LANES[labeler]:
            allowed = ", ".join(LANES[labeler])
            raise frame.FrameError(
                f"FIX: {labeler} may use only {allowed}" if allowed else f"FIX: {labeler} has no enabled lane"
            )
        self.labeler, self.rows, self.order = labeler, {r["custom_id"]: r for r in rows}, [r["custom_id"] for r in rows]
        self.rubric_sha256 = rubric_sha256  # the committed RUBRIC.md blob; a state made under another is void
        self.lanes = (lane,) if lane else LANES[labeler]
        self.results_path = runs_dir / f"{labeler}.results.jsonl"
        self.failed_path = runs_dir / f"{labeler}.failed.jsonl"
        self.labels_path = runs_dir / f"{labeler}.labels.jsonl"
        self.state_path = ledger.directory / "frame-label" / f"{labeler}.json"
        self.ledger, self.cfg, self.env, self.bulk, self.ingest = ledger, cfg, env, bulk, ingest
        self.chunk, self.now, self.sleep, self.echo = chunk, now, sleep, echo
        self.held: list[str] = []
        self.given_up: set[int] = set()  # chunks left for a rerun: polled once per run at most
        self.requeued: set[str] = set()  # custom_ids a dry run's load() took back from results or failed.jsonl

    def say(self, line: str) -> None:
        self.echo(self.ledger.redact(line))

    def worst(self, lane, ids: list[str]) -> Decimal:
        """Input tokens as chars/3 rounded up, full max_tokens out, batch prices, no cache discount.

        On Anthropic the system text may be written to the cache, which settlement counts at 2x
        input, so the hold counts it at 2x too and stays an upper bound.
        """
        anthropic = lane.provider == "anthropic"

        def tokens_in(row: dict) -> int:
            if anthropic:
                return math.ceil(len(row["user"]) / 3) + 2 * math.ceil(len(row["system"]) / 3)
            return math.ceil((len(row["system"]) + len(row["user"])) / 3)

        return sum((self.cfg.cost(lane, self.model, tokens_in(self.rows[c]), self.rows[c]["max_tokens"],
                                  mode="batch", when=self.now()) for c in ids), Decimal(0))

    def _read(self, path: Path) -> dict[str, dict]:
        return {row["custom_id"]: row for row in frame.read_jsonl(path)} if path.is_file() else {}

    def valid(self, cid: str, text: str, record: bool = False) -> bool:
        """True when the reply is one valid label for the one task this request asked about.

        With `record`, a stored result may also be the refusal record absorb wrote; a reply never is.
        """
        line = one_line(text)
        if len(line.splitlines()) != 1:  # ingest splits on U+2028, U+2029 and U+0085 too
            return False
        try:
            obj = json.loads(line)
        except (ValueError, RecursionError):
            return False
        allowed = {self.rows[cid]["task_id"]}
        if record and isinstance(obj, dict) and frame.is_refusal(obj):
            return frame.check_refusal(obj, allowed, self.labeler) is None
        return frame.check_label(obj, allowed, self.labeler) is None

    def load(self, write: bool = True) -> dict:
        if not self.state_path.is_file():
            if self.results_path.is_file() or self.failed_path.is_file():  # no state names their rubric
                raise frame.FrameError(
                    f"FIX: {self.results_path.parent} holds {self.labeler} results with no state file, so no "
                    f"RUBRIC.md hash vouches for them; they are void. Move runs/frame/{self.labeler}.* aside, "
                    "then label again")
            state = {"labeler": self.labeler, "rubric_sha256": self.rubric_sha256, "chunks": [], "errors": {}}
        else:
            try:
                state = json.loads(self.state_path.read_text(encoding="utf-8"))
            except ValueError:
                raise frame.FrameError(f"FIX: {self.state_path} is damaged; repair it before labeling") from None
            if state.get("rubric_sha256") != self.rubric_sha256:
                holds = [ch.get("hold") for ch in state.get("chunks", [])
                         if ch.get("status") in ("submitting", "submitted")]
                settle = "".join(f"; first settle open hold {h} with `p90 lanes reconcile {h}`" for h in holds)
                raise frame.FrameError(
                    f"FIX: {self.state_path} was made under another RUBRIC.md; its results are void. Move "
                    f"runs/frame/{self.labeler}.* and that state file aside, then label again{settle}")
        return self.migrate(state, write)

    def migrate(self, state: dict, write: bool) -> dict:
        """Requeue what older runs kept by mistake; a second call changes nothing.

        A stored result that is not a valid label becomes an "invalid" error. A failed.jsonl entry
        written under a lower cap is requeued with its count (two when it has none, from the old
        two-failure rule). Results and failed.jsonl are written before the state, so a stop between
        them loses an attempt count at worst and never counts one twice.
        """
        results, failed = self._read(self.results_path), self._read(self.failed_path)
        errors = state["errors"]
        # A chunk still open is counted when absorb collects it, so its custom_ids are left alone here.
        blocked = {c for ch in state["chunks"] if ch["status"] in ("submitting", "submitted") for c in ch["ids"]}
        bad = [c for c, r in results.items()
               if c in self.rows and c not in blocked and not self.valid(c, r["text"], record=True)]
        # An entry with no count was written under the old two-failure rule; one under a lower cap is resent too.
        old = [c for c, r in failed.items() if c in self.rows and c not in blocked and r.get("attempts", 2) < MAX_ATTEMPTS]
        if not write:  # a real load rewrites the files below, so only a dry run needs this
            self.requeued = set(bad) | set(old)
        for cid in bad:
            del results[cid]
            errors[cid] = {"kind": "invalid", "n": attempts(errors.get(cid)) + 1, "refused": refusals(errors.get(cid))}
        for cid in old:
            entry = failed.pop(cid)
            errors[cid] = {"kind": entry["error"], "n": entry.get("attempts", 2), "refused": 0}
        if write and bad:
            write_atomic(self.results_path, jsonl(results[c] for c in self.order if c in results))
        if write and old:
            write_atomic(self.failed_path, jsonl(failed[c] for c in self.order if c in failed))
        if write and (bad or old):
            self.save(state)
        return state

    def save(self, state: dict) -> None:
        write_atomic(self.state_path, json.dumps(state, indent=1))

    def plan(self, state: dict) -> list[list[str]]:
        """Fresh custom_ids in chunks; once none are left, the ones that errored fewer than MAX_ATTEMPTS times."""
        # A dry run migrates in memory only, so what load() took back is subtracted from the files on disk.
        done = (self._read(self.results_path).keys() | self._read(self.failed_path).keys()) - self.requeued
        blocked = {c for ch in state["chunks"] if ch["status"] in ("submitting", "submitted") for c in ch["ids"]}
        todo = [c for c in self.order if c not in done and c not in blocked]
        fresh = [c for c in todo if c not in state["errors"]] or [c for c in todo if c in state["errors"]]
        return [fresh[i:i + self.chunk] for i in range(0, len(fresh), self.chunk)]

    def dry_run(self) -> int:
        chunks = self.plan(self.load(write=False))
        if not self.lanes or self.lanes[0] not in self.cfg.lanes:
            raise frame.FrameError(f"FIX: {self.labeler} has no enabled lane")
        lane = self.cfg.lanes[self.lanes[0]]
        self.say(f"{self.labeler}: {sum(map(len, chunks))} of {len(self.order)} requests in {len(chunks)} chunks "
                 f"of up to {self.chunk}, model {self.model}, lanes {' then '.join(self.lanes)}")
        total = Decimal(0)
        for n, ids in enumerate(chunks, 1):
            worst = self.worst(lane, ids)
            total += worst
            self.say(f"chunk {n}: {span(ids)} worst case ${worst:.4f}")
        self.say(f"total worst case ${total:.4f} at {lane.id} batch prices; dry run, no call made")
        return 0

    def submit(self, state: dict, ids: list[str]) -> None:
        refused = []
        key = hashlib.sha256("\n".join([FAMILY, self.labeler, *ids]).encode()).hexdigest()
        holds = self.ledger.state()["holds"]
        pending = next((i for i, h in holds.items() if h.get("request_key") == key), None)
        if pending:  # a run stopped between its reserve and its state save
            self.held.append(
                f"held: hold {pending} already reserves custom_ids {span(ids)} but no chunk records it. If the "
                f"provider console shows no batch for them, run `p90 lanes reconcile {pending} --reason "
                f"'no batch landed' --cost 0`, then rerun.")
            raise Stop()
        if not self.lanes:
            refused.append(f"parked: {self.labeler} has no enabled lane")
        for lane_id in self.lanes:
            lane = self.cfg.lanes.get(lane_id)
            if lane is None:
                refused.append(f"parked: {lane_id} lane was removed from the factory")
                continue
            missing = [n for n in (lane.key_env, lane.account_env) if n and not self.env.get(n)]
            if missing:
                refused.append(f"parked: {lane_id} {', '.join(missing)} is not set")
                continue
            worst = self.worst(lane, ids)
            hold, why = self.ledger.reserve(
                lane, self.model, worst, now=self.now(), request_key=key, family_id=FAMILY, stage=self.labeler)
            if why:
                refused.append(f"parked: {lane_id} {why[0]}: {why[1]}")
                continue
            chunk = {"n": len(state["chunks"]) + 1, "first": ids[0], "last": ids[-1], "count": len(ids), "ids": ids,
                     "lane": lane_id, "hold": hold, "batch_id": "", "status": "submitting"}
            state["chunks"].append(chunk)
            self.save(state)  # before the submit, so a kill after it still blocks these custom_ids
            requests = [{**{k: self.rows[c][k] for k in ("custom_id", "system", "user", "max_tokens", "temperature")},
                         "schema": frame.LABEL_SCHEMA} for c in ids]
            try:
                batch_id = self.bulk.submit_bulk(lane, self.model, requests, env=self.env)
            except Exception as error:  # noqa: BLE001 - an unknown failure may have landed
                kind = getattr(error, "kind", "")
                if kind not in RELEASED_ON or getattr(error, "maybe_billed", True):
                    self.held.append(self.held_line(chunk))
                    raise Stop() from None
                if kind == "exhausted":
                    self.ledger.mark_exhausted(lane_id, error.reason, now=self.now())
                self.ledger.release(hold)
                chunk["status"] = "released"
                self.save(state)
                refused.append(f"parked: {lane_id} {kind}: {error.reason}")
                continue
            chunk.update(batch_id=batch_id, status="submitted")
            self.save(state)
            self.ledger.annotate_hold(hold, batch_id=batch_id)
            self.say(f"chunk {chunk['n']}: {span(ids)} submitted on {lane_id} as {batch_id}, worst case ${worst:.4f}")
            return
        self.held.extend(refused)
        raise Stop()

    def held_line(self, ch: dict) -> str:
        return (f"held: chunk {ch['n']} custom_ids {ch['first']}..{ch['last']} ({ch['count']}) on {ch['lane']}, "
                f"hold {ch['hold']}: its submit may have landed, so they are not sent again. If the provider "
                f"console shows the batch, rerun with --attach {ch['n']}=<batch id>; if it shows none, run "
                f"`p90 lanes reconcile {ch['hold']} --reason 'no batch landed' --cost 0`, then rerun.")

    def collect_open(self, state: dict) -> None:
        holds = self.ledger.state()["holds"]
        for ch in state["chunks"]:
            if ch["n"] in self.given_up:
                continue
            if ch["status"] == "settling":  # stopped around the settle; the ledger dedupes a repeat by batch id
                self.settle(ch)
                ch["status"] = "done"
                self.save(state)
            elif ch["status"] in ("submitting", "submitted") and ch["hold"] not in holds:
                ch["status"] = "reconciled"  # a person cleared the hold, so its custom_ids are free again
                self.save(state)
            elif ch["status"] == "submitting":
                self.held.append(self.held_line(ch))
                self.given_up.add(ch["n"])
            elif ch["status"] == "submitted":
                self.collect(state, ch)

    def collect(self, state: dict, ch: dict) -> None:
        lane = self.cfg.lanes.get(ch["lane"])
        if lane is None:
            self.given_up.add(ch["n"])
            self.held.append(
                f"held: chunk {ch['n']} batch {ch['batch_id']} uses removed lane {ch['lane']}; "
                f"reconcile with `p90 lanes reconcile {ch['hold']} --reason ...`"
            )
            return
        deadline = self.now() + MAX_WAIT
        while True:
            try:
                polled = self.bulk.poll_bulk(lane, ch["batch_id"], env=self.env)
            except Exception as error:  # noqa: BLE001
                if getattr(error, "kind", "") not in RETRY_POLL:
                    self.given_up.add(ch["n"])
                    if getattr(error, "status", None) == 404:
                        ch["gone"] = True  # --attach may now correct the batch id
                        self.save(state)
                    self.held.append(f"held: chunk {ch['n']} batch {ch['batch_id']} poll failed "
                                     f"({getattr(error, 'kind', type(error).__name__)}); the hold stays, rerun to collect")
                    return
                polled = None
            if polled is not None and polled.done:
                return self.absorb(state, ch, lane, polled)
            if self.now() >= deadline:
                self.given_up.add(ch["n"])
                self.held.append(f"pending: chunk {ch['n']} batch {ch['batch_id']} on {lane.id} not ended after 24 h")
                return
            self.say(f"chunk {ch['n']} batch {ch['batch_id']}: {json.dumps(polled.counts if polled else {})}")
            self.sleep(POLL_SECONDS + random.uniform(0, POLL_JITTER))

    def absorb(self, state: dict, ch: dict, lane, polled) -> None:
        items = {item.custom_id: item for item in polled.items}
        results, failed = self._read(self.results_path), self._read(self.failed_path)
        missing = [c for c in ch["ids"] if c not in items]
        if missing and polled.billed:
            # A billed batch that does not answer for a custom_id may be the wrong batch: keep the hold.
            for cid, item in items.items():
                if cid in self.rows and item.reply and self.valid(cid, item.reply.text):
                    results.setdefault(cid, {"custom_id": cid, "task_id": self.rows[cid]["task_id"], "text": item.reply.text})
            write_atomic(self.results_path, jsonl(results[c] for c in self.order if c in results))
            self.given_up.add(ch["n"])
            self.held.append(
                f"held: chunk {ch['n']} batch {ch['batch_id']} ended without a result for {span(missing)}, so the hold "
                f"stays and they are not sent again. Check the batch in the provider console, then run "
                f"`p90 lanes reconcile {ch['hold']} --reason '<what it shows>' --cost <its charge>` and rerun.")
            return
        tokens, cost, errored, invalid, refusing = [0, 0, 0], Decimal(0), 0, 0, 0
        for cid in ch["ids"]:
            item = items.get(cid)
            reply = item.reply if item else None
            if reply:
                for i, n in enumerate((reply.tokens_in, reply.tokens_out, reply.tokens_thinking)):
                    tokens[i] += n
                cost += self.cfg.cost(lane, self.model, reply.tokens_in, reply.tokens_out, reply.tokens_thinking,
                                      mode="batch", when=self.now())
            if reply and reply.refused:
                kind = "refusal"  # retried like an invalid reply
                refusing += 1
            elif reply and reply.text.strip():
                if self.valid(cid, reply.text):
                    results.setdefault(cid, {"custom_id": cid, "task_id": self.rows[cid]["task_id"], "text": reply.text})
                    state["errors"].pop(cid, None)
                    continue
                kind = "invalid"  # ingest would reject it, so it is resent like any other error
                invalid += 1
            else:
                kind = (item.error if item else "") or ("empty" if reply else "missing")
            errored += 1
            if kind == "exhausted":
                self.ledger.mark_exhausted(lane.id, "credit balance too low", now=self.now())
            if cid in failed:
                continue
            n = attempts(state["errors"].get(cid)) + 1
            refused = refusals(state["errors"].get(cid)) + (kind == "refusal")
            if n >= MAX_ATTEMPTS and refused:  # the last attempt is final; a refusal stores a refusal record
                record = {"task_id": self.rows[cid]["task_id"], "refused": refused, "tries": n}
                results.setdefault(cid, {"custom_id": cid, "task_id": record["task_id"], "text": json.dumps(record)})
                state["errors"].pop(cid, None)
            elif n >= MAX_ATTEMPTS:
                failed[cid] = {"custom_id": cid, "error": kind, "attempts": n}
                state["errors"].pop(cid, None)
            else:
                state["errors"][cid] = {"kind": kind, "n": n, "refused": refused}
        write_atomic(self.results_path, jsonl(results[c] for c in self.order if c in results))
        if failed:
            write_atomic(self.failed_path, jsonl(failed[c] for c in self.order if c in failed))
        ch.update(status="settling", cost_usd=str(cost), tokens=tokens)
        self.save(state)
        self.settle(ch)
        ch["status"] = "done"
        self.save(state)
        self.say(f"chunk {ch['n']}: {ch['count'] - errored} labeled, {errored} errored, ${cost:.4f}"
                 + (f" ({invalid} invalid)" if invalid else "") + (f" ({refusing} refused)" if refusing else ""))

    def settle(self, ch: dict) -> None:
        tokens = ch["tokens"]
        self.ledger.settle(
            ch["hold"], mode="batch", cost_usd=Decimal(ch["cost_usd"]), tokens_in=tokens[0], tokens_out=tokens[1],
            tokens_thinking=tokens[2], family_id=FAMILY, stage=self.labeler, batch_id=ch["batch_id"], over_hold=True)

    def attach(self, state: dict, pairs: list[str]) -> None:
        for pair in pairs:
            n, _, batch_id = pair.partition("=")
            ch = next((c for c in state["chunks"] if str(c["n"]) == n and (
                c["status"] == "submitting" or (c["status"] == "submitted" and c.get("gone")))), None)
            if ch is None or not re.fullmatch(r"[\w/.-]+", batch_id):
                raise frame.FrameError(f"FIX: --attach {pair}: no held chunk {n}, or not a batch id")
            if ch["lane"] not in self.cfg.lanes:
                raise frame.FrameError(
                    f"FIX: --attach {pair}: lane {ch['lane']} was removed; "
                    f"reconcile with `p90 lanes reconcile {ch['hold']} --reason ...`"
                )
            known = {c["batch_id"] for c in state["chunks"] if c is not ch} | {
                r["batch_id"] for r in self.ledger.records() if r.get("batch_id")}
            if batch_id in known:
                raise frame.FrameError(f"FIX: --attach {pair}: batch {batch_id} already belongs to another chunk")
            ch.pop("gone", None)
            ch.update(batch_id=batch_id, status="submitted")
            self.save(state)
            self.ledger.annotate_hold(ch["hold"], batch_id=batch_id)

    def run(self, attach: list[str] = ()) -> int:
        """The whole run holds an exclusive lock, so two runs never share one labeler's state."""
        self.state_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(self.state_path.with_suffix(".lock"), os.O_RDWR | os.O_CREAT, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                self.say("locked: another label run is active")
                return PARKED
            return self._run(list(attach))
        finally:
            os.close(fd)

    def _run(self, attach: list[str]) -> int:
        state = self.load()
        self.attach(state, attach)
        try:
            while True:
                self.collect_open(state)
                chunks = self.plan(state)
                if not chunks:
                    break
                for ids in chunks:
                    self.submit(state, ids)
        except Stop:
            self.collect_open(state)
        return self.finish()

    def finish(self) -> int:
        results, failed = self._read(self.results_path), self._read(self.failed_path)
        fixes: list[str] = []
        added = present = 0
        if results:
            texts = (one_line(results[c]["text"]) for c in self.order if c in results)
            write_atomic(self.labels_path, "".join(t + "\n" for t in texts))
            added, present, fixes = self.ingest(self.labels_path)
        for line in fixes:
            self.echo(line)
        for line in dict.fromkeys(self.held):
            self.say(line)
        refused = sum(is_record(r["text"]) for r in results.values())
        self.say(f"{self.labeler}: {len(results) - refused} of {len(self.order)} labeled, {refused} refused, "
                 f"{len(failed)} failed; ingest {added} added, {present} already present, {len(fixes)} rejected")
        return PARKED if self.held else (1 if fixes or failed else 0)


def _cmd_label(args) -> int:
    from p90.factory import sdk_providers
    from p90.factory.lanes import load_lanes
    from p90.factory.ledger import Ledger

    frame_dir = frame._frame_dir(args)
    runs = frame.repo_root() / "runs" / "frame"
    prompts = runs / f"{args.labeler}.prompts.jsonl"
    if not prompts.is_file():
        frame.write_jsonl(prompts, frame.build_prompts(frame_dir, args.labeler))
    cfg = load_lanes()
    rubric, rubric_sha256 = frame.committed_rubric(frame_dir)
    run = LabelRun(
        args.labeler, frame.read_jsonl(prompts), runs_dir=runs, ledger=Ledger(cfg=cfg), cfg=cfg, env=os.environ,
        bulk=sdk_providers, ingest=lambda path: frame.ingest(frame_dir, args.labeler, path), chunk=args.chunk,
        lane=args.lane, rubric=rubric, rubric_sha256=rubric_sha256, echo=lambda line: print(line, flush=True),
    )
    return run.dry_run() if args.dry_run else run.run(args.attach or [])


def register(add) -> None:
    p = add("label", _cmd_label, "Label every statement for one labeler in bulk batches (resumable, ledger-held)")
    p.add_argument("--labeler", required=True, choices=sorted(frame.LABELERS))
    p.add_argument("--lane", default=None, help="Use only this one of the labeler's lanes")
    p.add_argument("--chunk", type=int, default=CHUNK, help=f"Requests per batch (default {CHUNK})")
    p.add_argument("--dry-run", action="store_true", help="Print chunks and worst cases; make no call")
    p.add_argument("--attach", action="append", metavar="N=BATCH_ID",
                   help="Record the batch a held chunk's submit created, found in the provider console")
