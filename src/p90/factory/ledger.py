"""Append-only spend ledger and lane state, safe for concurrent processes.

Totals are always recomputed from `ledger.jsonl`; nothing is cached in memory. A call
first takes a hold for its worst-case cost, so two writers cannot both spend the same
budget. A hold left by a killed process stays counted: the call may have been billed.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import uuid
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import ROUND_UP, Decimal
from pathlib import Path

from p90.factory.lanes import Lane, LaneConfig, load_lanes, refusal

STATE_ENV = "P90_STATE_DIR"
MODES = ("standard", "batch")
TOKEN_FIELDS = ("tokens_in", "tokens_out", "tokens_thinking")
# Written by this code, so a caller never rewrites them, and redaction spares them only when
# they hold a value this code chose (a configured lane or model, a mode, our own id or stamp).
OWN_FIELDS = ("lane", "model", "mode", "ts", "usd", "hold_id")


class LedgerError(RuntimeError):
    """The ledger cannot be trusted, so nothing more may be spent."""


def state_dir() -> Path:
    return Path(os.environ.get(STATE_ENV) or "~/.local/state/p90").expanduser()


class Ledger:
    def __init__(
        self, directory: Path | None = None, *, secrets: Iterable[str] | None = None, cfg: LaneConfig | None = None,
    ):
        """With no `secrets`, every configured key found in the environment is redacted."""
        self.directory = Path(directory) if directory else state_dir()
        self.path = self.directory / "ledger.jsonl"
        self.state_path = self.directory / "lanes-state.json"
        self._cfg = cfg
        if secrets is None:
            secrets = self.cfg.secrets(os.environ)
        found = {s for s in secrets if s}
        found |= {json.dumps(s)[1:-1] for s in found}  # as it would appear inside JSON text
        self.secrets = tuple(sorted(found, key=len, reverse=True))

    @property
    def cfg(self) -> LaneConfig:
        if self._cfg is None:
            self._cfg = load_lanes()
        return self._cfg

    def redact(self, text: str) -> str:
        for secret in self.secrets:
            text = text.replace(secret, "[REDACTED]")
        return text

    def _clean(self, value, name: str = ""):
        """Redact keys and string values at any depth before they are serialized, sparing our own fields."""
        if isinstance(value, dict):
            return {self._clean_key(key): self._clean(item, key) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [self._clean(item) for item in value]
        if not isinstance(value, str):
            return value
        cleaned = self.redact(value)
        return value if cleaned != value and self._own_value(name, value) else cleaned

    def _clean_key(self, key):
        """A lane id or one of our hold ids is ours; any other key is redacted like a value."""
        if not isinstance(key, str) or key in self.cfg.lanes or re.fullmatch(r"[0-9a-f]{32}", key):
            return key
        return self.redact(key)

    def _own_value(self, name: str, value: str) -> bool:
        if name == "lane":
            return value in self.cfg.lanes
        if name == "model":
            return any(value in lane.models for lane in self.cfg.lanes.values())
        if name == "mode":
            return value in MODES
        return name in ("ts", "usd", "hold_id")  # made here from a clock, a Decimal and uuid4

    @contextmanager
    def locked(self) -> Iterator[None]:
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(self.directory / "ledger.lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)

    def records(self) -> list[dict]:
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return []
        except UnicodeDecodeError:
            raise LedgerError(f"{self.path} is damaged; repair it before spending.") from None
        records = []
        for number, line in enumerate(lines, 1):
            try:
                row = json.loads(line)
                cost = Decimal(str(row["cost_usd"]))
                if not (isinstance(row["lane"], str) and row["lane"] and cost.is_finite() and cost >= 0):
                    raise ValueError
            except (ValueError, KeyError, TypeError, ArithmeticError):
                raise LedgerError(f"{self.path} line {number} is damaged; repair it before spending.") from None
            records.append(row)
        return records

    def spent(self, lane_id: str) -> Decimal:
        return sum((Decimal(str(r["cost_usd"])) for r in self.records() if r["lane"] == lane_id), Decimal(0))

    def state(self) -> dict:
        try:
            state = json.loads(self.state_path.read_text(encoding="utf-8"))
            for hold in state["holds"].values():
                usd = Decimal(hold["usd"])
                if not (hold["lane"] and usd.is_finite() and usd >= 0):
                    raise ValueError
            if not all(isinstance(entry["reason"], str) for entry in state["exhausted"].values()):
                raise ValueError
            for entry in state.setdefault("parked", {}).values():
                if not isinstance(entry["reason"], str) or datetime.fromisoformat(entry["until"]).tzinfo is None:
                    raise ValueError
        except FileNotFoundError:
            return {"exhausted": {}, "holds": {}, "parked": {}}
        except (ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
            raise LedgerError(f"{self.state_path} is damaged; repair it before spending.") from None
        return state

    def _write_state(self, state: dict) -> None:
        temp = self.state_path.with_suffix(".tmp")
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(self._clean(state), indent=1))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, self.state_path)

    def settled(self) -> set[str]:
        """Ids of holds that already have their ledger row."""
        return {r["hold_id"] for r in self.records() if r.get("hold_id")}

    def held(self, lane_id: str, state: dict | None = None) -> Decimal:
        """A hold whose row is already written (a crash before it was dropped) counts once, as spent."""
        holds, done = (state or self.state())["holds"], self.settled()
        return sum(
            (Decimal(h["usd"]) for i, h in holds.items() if h["lane"] == lane_id and i not in done), Decimal(0)
        )

    def _append(
        self, *, lane: str, model: str, mode: str, cost_usd: Decimal, tokens_in: int = 0,
        tokens_out: int = 0, tokens_thinking: int = 0, request_id: str = "",
        family_id: str = "", stage: str = "", ts: datetime | None = None, hold_id: str = "", note: str = "",
        batch_id: str = "",
    ) -> None:
        tokens = dict(zip(TOKEN_FIELDS, (tokens_in, tokens_out, tokens_thinking)))
        if not lane or mode not in MODES or not cost_usd.is_finite() or cost_usd < 0 or min(tokens.values()) < 0:
            raise ValueError(f"Refusing a ledger record with lane={lane!r}, mode={mode!r}, cost={cost_usd}.")
        record = {
            "ts": (ts or datetime.now(timezone.utc)).isoformat(),
            "lane": lane, "model": model, "mode": mode, **tokens,
            "cost_usd": float(cost_usd.quantize(Decimal("1e-10"), rounding=ROUND_UP)),
            "request_id": request_id, "family_id": family_id, "stage": stage, "hold_id": hold_id,
            **({"note": note} if note else {}), **({"batch_id": batch_id} if batch_id else {}),
        }
        line = (json.dumps(self._clean(record)) + "\n").encode()
        fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            if os.write(fd, line) != len(line):
                raise LedgerError(f"Short write to {self.path}.")
            os.fsync(fd)
        finally:
            os.close(fd)

    def append(self, **record) -> None:
        with self.locked():
            self._append(**record)

    def reserve(self, lane: Lane, model: str, worst: Decimal, *, now: datetime, **meta: str):
        """(hold_id, None) with the worst case set aside, or (None, (code, reason)).

        A request whose `request_key` already has a hold gets (None, ("pending", that hold's id)).
        """
        if not worst.is_finite() or worst < 0:
            raise ValueError(f"Refusing a hold with worst={worst}.")
        if now.tzinfo is None:
            raise ValueError("Refusing a hold stamped with a clock that has no timezone.")
        if set(meta) & {*OWN_FIELDS, "pid"}:
            raise ValueError(f"reserve cannot take {sorted(set(meta) & {*OWN_FIELDS, 'pid'})} as meta.")
        with self.locked():
            state = self.state()
            key = meta.get("request_key")
            # Checked under the lock, so two workers routing one request make one hold, one submit.
            pending = next((i for i, h in state["holds"].items() if key and h.get("request_key") == key), None)
            if pending:
                return None, ("pending", pending)
            if lane.id in state["exhausted"]:
                return None, ("exhausted", state["exhausted"][lane.id]["reason"])
            until = self.parked_until(lane.id, now, state)
            if until:
                return None, ("parked", f"parked until {until.isoformat()}: {state['parked'][lane.id]['reason']}")
            committed = self.spent(lane.id) + self.held(lane.id, state)
            refused = refusal(lane, model, committed=committed, worst=worst, now=now)
            if refused:
                return None, refused
            hold_id = uuid.uuid4().hex
            state["holds"][hold_id] = {
                **meta, "lane": lane.id, "model": model, "usd": str(worst), "ts": now.isoformat(),
                "pid": os.getpid(),
            }
            self._write_state(state)
            return hold_id, None

    def settle(self, hold_id: str, *, over_hold: bool = False, **record) -> bool:
        """Record what the call really cost and drop its hold, once per hold.

        The row carries the hold id (and a batch's id), so a second settle, or one rerun after
        a crash between the row and the state write, only drops the hold and returns False.
        Lane and model come from the hold; a record naming others is refused. So is a cost
        above the hold, which could pass the lane's stop, unless `over_hold` says the cost is
        the provider's own usage or a person's reading of the console.
        """
        with self.locked():
            state = self.state()
            hold = state["holds"].get(hold_id)
            rows = self.records()
            batches = {r["batch_id"] for r in rows if r.get("batch_id")}
            if (hold_id and hold_id in {r.get("hold_id") for r in rows}) or record.get("batch_id") in batches:
                if hold is not None:
                    del state["holds"][hold_id]
                    self._write_state(state)
                return False
            if hold is None:
                raise LedgerError("settle: no such hold; nothing was recorded.")
            for field in ("lane", "model"):
                if record.setdefault(field, hold[field]) != hold[field]:
                    raise ValueError(f"settle: the record's {field} is not the hold's {hold[field]!r}.")
            if not over_hold and Decimal(str(record.get("cost_usd", 0))) > Decimal(hold["usd"]):
                raise ValueError(f"settle: cost {record['cost_usd']} is above the hold of {hold['usd']}; the hold stays.")
            self._append(**record, hold_id=hold_id)
            del state["holds"][hold_id]
            self._write_state(state)
            return True

    def reconcile(self, hold_id: str, reason: str, cost_usd: Decimal | None = None) -> bool:
        """Clear a kept hold by hand with a logged reason, charging `cost_usd` or else the worst case.

        A kept hold may have been billed, so it is never just dropped. False when its row was
        already written (a crash between the row and the state write): the hold is dropped and
        nothing more is charged.
        """
        hold = self.state()["holds"].get(hold_id)
        if hold is None or not reason.strip():
            raise LedgerError("reconcile needs a hold that exists and a reason.")
        cost = Decimal(hold["usd"]) if cost_usd is None else cost_usd
        mode = "batch" if hold.get("request_key") else "standard"
        return self.settle(
            hold_id, mode=mode, cost_usd=cost, family_id=hold.get("family_id", ""), stage=hold.get("stage", ""),
            note=f"reconciled: {reason}", over_hold=cost_usd is not None,  # a person read the console
        )

    def reconcile_orphans(self) -> list[str]:
        """Charge, at the worst case, every call hold whose process has died.

        Such a call may have been billed before the kill, so its hold is never just dropped.
        A batch hold is left alone: the next route for that request collects it. Daemons that start
        together see the same orphans; one that finds a hold already settled by another skips it.
        """
        orphans = [
            hold_id for hold_id, hold in self.state()["holds"].items()
            if isinstance(hold.get("pid"), int) and not hold.get("request_key") and not _alive(hold["pid"])
        ]
        charged = []
        for hold_id in orphans:
            try:
                wrote = self.reconcile(hold_id, "the process holding it ended before the call settled")
            except LedgerError:
                if hold_id in self.state()["holds"]:
                    raise
                continue  # another daemon settled it between our read and this call
            if wrote:  # False: another daemon wrote its row first and settle only dropped the hold
                charged.append(hold_id)
        return charged

    def _reply_path(self, key: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{64}", key):
            raise ValueError("reply key must be a sha256 hex digest")
        return self.directory / "replies" / f"{key}.json"

    def store_reply(self, key: str, reply: dict) -> None:
        """Keep a paid reply so a rerun of its stage gets it back instead of buying it again."""
        path = self._reply_path(key)
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        temp = path.with_suffix(f".{os.getpid()}.tmp")
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(self._clean(reply), handle)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)

    def cached_reply(self, key: str) -> dict | None:
        try:
            return json.loads(self._reply_path(key).read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            return None

    def forget_replies(self, family_id: str, stage: str, model: str) -> None:
        """Drop kept replies a gate rejected, so the retry asks the model again."""
        wanted = (self.redact(family_id), self.redact(stage), model)
        for path in (self.directory / "replies").glob("*.json"):
            reply = self.cached_reply(path.stem)
            if reply and (reply.get("family_id"), reply.get("stage"), reply.get("model")) == wanted:
                path.unlink(missing_ok=True)

    def release(self, hold_id: str) -> None:
        """Drop a hold for a call that was certainly not billed."""
        with self.locked():
            state = self.state()
            state["holds"].pop(hold_id, None)
            self._write_state(state)

    def annotate_hold(self, hold_id: str, **meta: str) -> None:
        if set(meta) & set(OWN_FIELDS):
            raise ValueError(f"annotate_hold cannot change {sorted(set(meta) & set(OWN_FIELDS))}.")
        with self.locked():
            state = self.state()
            state["holds"][hold_id].update(meta)
            self._write_state(state)

    def park(self, lane_id: str, until: datetime, reason: str) -> None:
        """Close a lane until `until` (a usage limit or a long rate limit). A later time wins."""
        if until.tzinfo is None:
            raise ValueError("Refusing a park time without a timezone.")
        with self.locked():
            state = self.state()
            old = state["parked"].get(lane_id)
            if old is None or datetime.fromisoformat(old["until"]) < until:
                state["parked"][lane_id] = {"until": until.isoformat(), "reason": reason}
            self._write_state(state)

    def parked_until(self, lane_id: str, now: datetime, state: dict | None = None) -> datetime | None:
        entry = (state or self.state())["parked"].get(lane_id)
        until = datetime.fromisoformat(entry["until"]) if entry else None
        return until if until and now < until else None

    def mark_exhausted(self, lane_id: str, reason: str, *, now: datetime | None = None) -> None:
        """Permanent until someone removes the entry from lanes-state.json."""
        with self.locked():
            state = self.state()
            stamp = (now or datetime.now(timezone.utc)).isoformat()
            state["exhausted"].setdefault(lane_id, {"reason": reason, "ts": stamp})
            self._write_state(state)


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def lane_status(cfg: LaneConfig, ledger: Ledger, now: datetime) -> list[dict]:
    state = ledger.state()
    rows = []
    for lane in cfg.lanes.values():
        spent, held = ledger.spent(lane.id), ledger.held(lane.id, state)
        parked_until = ledger.parked_until(lane.id, now, state)
        remaining = lane.budget_usd - spent - held if lane.kind == "credit" else None
        if not lane.enabled:
            status, reason = "disabled", "lane is disabled"
        elif lane.not_after is not None and now >= lane.not_after:
            status, reason = "expired", f"lane expired at {lane.not_after.isoformat()}"
        elif lane.id in state["exhausted"]:
            status, reason = "exhausted", state["exhausted"][lane.id]["reason"]
        elif parked_until:
            status, reason = "parked", f"until {parked_until.isoformat()}: {state['parked'][lane.id]['reason']}"
        elif remaining is not None and remaining <= 0:
            status, reason = "exhausted", "budget spent"
        else:
            status, reason = "open", ""
        rows.append({
            "lane": lane.id, "kind": lane.kind, "spent": spent, "held": held,
            "remaining": remaining, "state": status, "reason": ledger.redact(reason),
            "parked_until": parked_until if status == "parked" else None,
        })
    return rows
