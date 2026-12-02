"""Whether each model's output passed the gates, so escalation and cost can be judged.

Money comes only from the ledger. An outcome row says pass or fail and nothing else.
"""
from __future__ import annotations

import json
import os
from collections import deque
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from p90.factory.ledger import Ledger, LedgerError

_MAX_CACHE_ENTRIES = 32
_OUTCOMES_CACHE: dict[Path, tuple[tuple[int, int, int, int], tuple[dict, ...]]] = {}
_HEALTH_CACHE: dict[tuple[Path, int], tuple[tuple[int, int, int, int], dict[str, dict[str, tuple[int, int]]]]] = {}


def _evict_path(path: Path) -> None:
    _OUTCOMES_CACHE.pop(path, None)
    for key in [k for k in _HEALTH_CACHE if k[0] == path]:
        _HEALTH_CACHE.pop(key, None)


def _read_outcomes(ledger: Ledger) -> tuple[tuple[int, int, int, int] | None, tuple[dict, ...]]:
    path = ledger.directory / "outcomes.jsonl"
    try:
        st = os.stat(path)
    except FileNotFoundError:
        _evict_path(path)
        return None, ()
    stat_key = (st.st_dev, st.st_ino, st.st_mtime_ns, st.st_size)
    cached = _OUTCOMES_CACHE.get(path)
    if cached is not None and cached[0] == stat_key:
        return stat_key, cached[1]
    try:
        with open(path, encoding="utf-8") as handle:
            fst = os.fstat(handle.fileno())
            stat_key = (fst.st_dev, fst.st_ino, fst.st_mtime_ns, fst.st_size)
            text = handle.read()
    except FileNotFoundError:
        _evict_path(path)
        return None, ()
    except UnicodeDecodeError:
        _evict_path(path)
        raise LedgerError(f"{path} is damaged; repair it before routing.") from None
    rows = []
    for number, line in enumerate(text.splitlines(), 1):
        try:
            row = json.loads(line)
            if not (all(isinstance(row[k], str) for k in ("family_id", "stage", "model"))
                    and isinstance(row["passed"], bool)):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            _evict_path(path)
            raise LedgerError(f"{path} line {number} is damaged; repair it before routing.") from None
        rows.append(row)
    parsed = tuple(rows)
    if len(_OUTCOMES_CACHE) >= _MAX_CACHE_ENTRIES:
        _OUTCOMES_CACHE.clear()
    _OUTCOMES_CACHE[path] = (stat_key, parsed)
    return stat_key, parsed


def record_outcome(ledger: Ledger, family_id: str, stage: str, model: str, passed: bool) -> None:
    row = {
        "ts": datetime.now(timezone.utc).isoformat(), "family_id": family_id, "stage": stage,
        "model": model, "passed": bool(passed),
    }
    line = (ledger.redact(json.dumps(row)) + "\n").encode()
    path = ledger.directory / "outcomes.jsonl"
    with ledger.locked():
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            if os.write(fd, line) != len(line):
                raise LedgerError(f"Short write to {path}.")
            os.fsync(fd)
        finally:
            os.close(fd)
    _evict_path(path)
    if not passed:
        ledger.forget_replies(family_id, stage, model)


def outcomes(ledger: Ledger) -> list[dict]:
    _, rows = _read_outcomes(ledger)
    return [dict(row) for row in rows]


def failed_models(ledger: Ledger, family_id: str, stage: str) -> list[str]:
    _, rows = _read_outcomes(ledger)
    return [
        row["model"] for row in rows
        if row["family_id"] == family_id and row["stage"] == stage and not row["passed"]
    ]


def stage_health(ledger: Ledger, stage: str, *, window: int = 30) -> dict[str, tuple[int, int]]:
    """Per model, (passed, total) over its most recent `window` outcomes for `stage` across all families."""
    if window < 1:
        raise ValueError("window must be positive")
    path = ledger.directory / "outcomes.jsonl"
    stat_key, rows = _read_outcomes(ledger)
    if stat_key is None:
        return {}
    cache_key = (path, window)
    cached = _HEALTH_CACHE.get(cache_key)
    if cached is not None and cached[0] == stat_key:
        return dict(cached[1].get(stage, {}))
    windows: dict[str, dict[str, deque[bool]]] = {}
    for row in rows:
        per_model = windows.setdefault(row["stage"], {})
        bucket = per_model.get(row["model"])
        if bucket is None:
            bucket = deque(maxlen=window)
            per_model[row["model"]] = bucket
        bucket.append(row["passed"])
    summary = {
        row_stage: {model: (sum(bucket), len(bucket)) for model, bucket in per_model.items()}
        for row_stage, per_model in windows.items()
    }
    if len(_HEALTH_CACHE) >= _MAX_CACHE_ENTRIES:
        _HEALTH_CACHE.clear()
    _HEALTH_CACHE[cache_key] = (stat_key, summary)
    return dict(summary.get(stage, {}))


def report(ledger: Ledger) -> list[dict]:
    """Per family: what the ledger says it spent, and how many of its stages passed the gates.

    Calls outside a family (smoke calls) are left out.
    """
    passed = {(row["family_id"], row["stage"]) for row in outcomes(ledger) if row["passed"]}
    families: dict[str, dict] = {family: _empty(family) for family, _stage in passed}
    for row in ledger.records():
        family = row.get("family_id") or ""
        if family:
            entry = families.setdefault(family, _empty(family))
            entry["calls"] += 1
            entry["spent_usd"] += Decimal(str(row["cost_usd"]))
            entry["models"].add(row["model"])
    result = []
    for family, entry in sorted(families.items()):
        stages = len({stage for owner, stage in passed if owner == family})
        result.append({
            **entry, "models": sorted(entry["models"]), "stages_passed": stages,
            "cost_per_passed_stage": entry["spent_usd"] / stages if stages else None,
        })
    return result


def _empty(family: str) -> dict:
    return {"family_id": family, "calls": 0, "spent_usd": Decimal(0), "models": set()}
