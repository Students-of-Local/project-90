"""Whether each model's output passed the gates, so escalation and cost can be judged.

Money comes only from the ledger. An outcome row says pass or fail and nothing else.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from decimal import Decimal

from p90.factory.ledger import Ledger, LedgerError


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
    if not passed:
        ledger.forget_replies(family_id, stage, model)


def outcomes(ledger: Ledger) -> list[dict]:
    path = ledger.directory / "outcomes.jsonl"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    except UnicodeDecodeError:
        raise LedgerError(f"{path} is damaged; repair it before routing.") from None
    rows = []
    for number, line in enumerate(text.splitlines(), 1):
        try:
            row = json.loads(line)
            if not (all(isinstance(row[k], str) for k in ("family_id", "stage", "model"))
                    and isinstance(row["passed"], bool)):
                raise ValueError
        except (ValueError, KeyError, TypeError):
            raise LedgerError(f"{path} line {number} is damaged; repair it before routing.") from None
        rows.append(row)
    return rows


def failed_models(ledger: Ledger, family_id: str, stage: str) -> list[str]:
    return [
        row["model"] for row in outcomes(ledger)
        if row["family_id"] == family_id and row["stage"] == stage and not row["passed"]
    ]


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
