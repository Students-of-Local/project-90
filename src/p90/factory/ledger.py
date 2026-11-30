"""Append-only spend ledger and lane state, safe for concurrent processes.

Totals are always recomputed from `ledger.jsonl`; nothing is cached in memory. A call
first takes a hold for its worst-case cost, so two writers cannot both spend the same
budget. A hold left by a killed process stays counted: the call may have been billed.
"""
from __future__ import annotations

import fcntl
import json
import os
import uuid
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import ROUND_UP, Decimal
from pathlib import Path

from p90.factory.lanes import Lane, LaneConfig, refusal

STATE_ENV = "P90_STATE_DIR"
MODES = ("standard", "batch")
TOKEN_FIELDS = ("tokens_in", "tokens_out", "tokens_thinking")
OWN_FIELDS = ("lane", "model", "mode", "ts", "usd")  # written by this code, so never rewritten


class LedgerError(RuntimeError):
    """The ledger cannot be trusted, so nothing more may be spent."""


def state_dir() -> Path:
    return Path(os.environ.get(STATE_ENV) or "~/.local/state/p90").expanduser()


class Ledger:
    def __init__(self, directory: Path | None = None, *, secrets: Iterable[str] = ()):
        self.directory = Path(directory) if directory else state_dir()
        self.path = self.directory / "ledger.jsonl"
        self.state_path = self.directory / "lanes-state.json"
        found = {s for s in secrets if s}
        found |= {json.dumps(s)[1:-1] for s in found}  # as it would appear inside JSON text
        self.secrets = tuple(sorted(found, key=len, reverse=True))

    def redact(self, text: str) -> str:
        for secret in self.secrets:
            text = text.replace(secret, "[REDACTED]")
        return text

    def _clean(self, value, name: str = ""):
        """Redact string values before they are serialized, leaving keys and our own fields."""
        if isinstance(value, dict):
            return {key: self._clean(item, key) for key, item in value.items()}
        return self.redact(value) if isinstance(value, str) and name not in OWN_FIELDS else value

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
        except FileNotFoundError:
            return {"exhausted": {}, "holds": {}}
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

    def held(self, lane_id: str, state: dict | None = None) -> Decimal:
        holds = (state or self.state())["holds"].values()
        return sum((Decimal(h["usd"]) for h in holds if h["lane"] == lane_id), Decimal(0))

    def _append(
        self, *, lane: str, model: str, mode: str, cost_usd: Decimal, tokens_in: int = 0,
        tokens_out: int = 0, tokens_thinking: int = 0, request_id: str = "",
        family_id: str = "", stage: str = "", ts: datetime | None = None,
    ) -> None:
        tokens = dict(zip(TOKEN_FIELDS, (tokens_in, tokens_out, tokens_thinking)))
        if not lane or mode not in MODES or not cost_usd.is_finite() or cost_usd < 0 or min(tokens.values()) < 0:
            raise ValueError(f"Refusing a ledger record with lane={lane!r}, mode={mode!r}, cost={cost_usd}.")
        record = {
            "ts": (ts or datetime.now(timezone.utc)).isoformat(),
            "lane": lane, "model": model, "mode": mode, **tokens,
            "cost_usd": float(cost_usd.quantize(Decimal("1e-10"), rounding=ROUND_UP)),
            "request_id": request_id, "family_id": family_id, "stage": stage,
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
        """(hold_id, None) with the worst case set aside, or (None, (code, reason))."""
        if not worst.is_finite() or worst < 0:
            raise ValueError(f"Refusing a hold with worst={worst}.")
        with self.locked():
            state = self.state()
            if lane.id in state["exhausted"]:
                return None, ("exhausted", state["exhausted"][lane.id]["reason"])
            committed = self.spent(lane.id) + self.held(lane.id, state)
            refused = refusal(lane, model, committed=committed, worst=worst, now=now)
            if refused:
                return None, refused
            hold_id = uuid.uuid4().hex
            state["holds"][hold_id] = {
                **meta, "lane": lane.id, "model": model, "usd": str(worst), "ts": now.isoformat(),
            }
            self._write_state(state)
            return hold_id, None

    def settle(self, hold_id: str, **record) -> None:
        """Record what the call really cost and drop its hold (in that order)."""
        with self.locked():
            self._append(**record)
            state = self.state()
            state["holds"].pop(hold_id, None)
            self._write_state(state)

    def release(self, hold_id: str) -> None:
        """Drop a hold for a call that was certainly not billed."""
        with self.locked():
            state = self.state()
            state["holds"].pop(hold_id, None)
            self._write_state(state)

    def annotate_hold(self, hold_id: str, **meta: str) -> None:
        with self.locked():
            state = self.state()
            state["holds"][hold_id].update(meta)
            self._write_state(state)

    def mark_exhausted(self, lane_id: str, reason: str, *, now: datetime | None = None) -> None:
        """Permanent until someone removes the entry from lanes-state.json."""
        with self.locked():
            state = self.state()
            stamp = (now or datetime.now(timezone.utc)).isoformat()
            state["exhausted"].setdefault(lane_id, {"reason": reason, "ts": stamp})
            self._write_state(state)


def lane_status(cfg: LaneConfig, ledger: Ledger, now: datetime) -> list[dict]:
    state = ledger.state()
    rows = []
    for lane in cfg.lanes.values():
        spent, held = ledger.spent(lane.id), ledger.held(lane.id, state)
        remaining = lane.budget_usd - spent - held if lane.kind == "credit" else None
        if not lane.enabled:
            status, reason = "disabled", "lane is disabled"
        elif lane.not_after is not None and now >= lane.not_after:
            status, reason = "expired", f"lane expired at {lane.not_after.isoformat()}"
        elif lane.id in state["exhausted"]:
            status, reason = "exhausted", state["exhausted"][lane.id]["reason"]
        elif remaining is not None and remaining <= 0:
            status, reason = "exhausted", "budget spent"
        else:
            status, reason = "open", ""
        rows.append({
            "lane": lane.id, "kind": lane.kind, "spent": spent, "held": held,
            "remaining": remaining, "state": status, "reason": reason,
        })
    return rows
