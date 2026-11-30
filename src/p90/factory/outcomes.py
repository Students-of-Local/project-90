"""Whether each model's output passed the gates, so escalation and cost can be judged."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from decimal import Decimal

from p90.factory.ledger import Ledger


def record_outcome(
    ledger: Ledger, family_id: str, stage: str, model: str, passed: bool, cost_usd: Decimal
) -> None:
    row = {
        "ts": datetime.now(timezone.utc).isoformat(), "family_id": family_id, "stage": stage,
        "model": model, "passed": bool(passed), "cost_usd": float(cost_usd),
    }
    line = (ledger.redact(json.dumps(row)) + "\n").encode()
    with ledger.locked():
        fd = os.open(ledger.directory / "outcomes.jsonl", os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)


def outcomes(ledger: Ledger) -> list[dict]:
    try:
        text = (ledger.directory / "outcomes.jsonl").read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    return [json.loads(line) for line in text.splitlines()]


def failed_models(ledger: Ledger, family_id: str, stage: str) -> list[str]:
    return [
        row["model"] for row in outcomes(ledger)
        if row["family_id"] == family_id and row["stage"] == stage and not row["passed"]
    ]


def report(ledger: Ledger) -> list[dict]:
    """Per model: what it cost for each family stage it got through the gates."""
    rows = outcomes(ledger)
    result = []
    for model in sorted({row["model"] for row in rows}):
        mine = [row for row in rows if row["model"] == model]
        cost = sum((Decimal(str(row["cost_usd"])) for row in mine), Decimal(0))
        stages = len({(row["family_id"], row["stage"]) for row in mine if row["passed"]})
        result.append({
            "model": model, "attempts": len(mine), "failed": sum(not row["passed"] for row in mine),
            "stages_passed": stages, "cost_usd": cost,
            "cost_per_passed_stage": cost / stages if stages else None,
        })
    return result
