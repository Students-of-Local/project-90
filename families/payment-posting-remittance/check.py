"""Deterministic checker for payment-posting-remittance (ISO 20022 camt.054 + exact cent arithmetic)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import (  # noqa: E402
    check_json_object_keys,
    check_sendback_runtime,
    checker_cli,
    grade_prefix,
    make_classify,
)

REQUIRED_INPUTS = ["remittance_text", "payment_cents", "open_invoices", "short_pay_reason"]


def check_runtime(case_input: Any, output: str) -> list[str]:
    handled, sb_errs = check_sendback_runtime(case_input, output, REQUIRED_INPUTS)
    if handled:
        return sb_errs

    val, errs = check_json_object_keys(output, {"postings", "unapplied_cents", "short_pay_reason"})
    if errs or val is None:
        return errs

    fixes: list[str] = []
    postings = val["postings"]
    unapplied = val["unapplied_cents"]
    sp_reason = val["short_pay_reason"]

    if not isinstance(postings, list):
        fixes.append("FIX: 'postings' must be a list of {invoice, amount_applied_cents} objects.")
    if isinstance(unapplied, bool) or not isinstance(unapplied, int) or unapplied < 0:
        fixes.append("FIX: 'unapplied_cents' must be a non-negative integer.")
    if sp_reason is not None and (not isinstance(sp_reason, str) or not sp_reason.strip()):
        fixes.append("FIX: 'short_pay_reason' must be a non-empty reason string or null.")
    if fixes:
        return fixes

    # Verify exact cent reconciliation and invoice existence/bounds against case_input (structured or messy text)
    raw_invs = case_input.get("open_invoices")
    pay_cents = case_input.get("payment_cents")
    if raw_invs is None and isinstance(case_input.get("text"), str):
        import re as _re
        m_inv = _re.search(r"open_invoices\s*[:=]\s*(\[[^\n]+\])", case_input["text"])
        if m_inv:
            try:
                raw_invs = json.loads(m_inv.group(1))
            except Exception:
                raw_invs = []
        m_pay = _re.search(r"payment_cents\s*[:=]\s*(\d+)", case_input["text"])
        if m_pay:
            pay_cents = int(m_pay.group(1))
    inv_map = {
        row["invoice"]: int(row["open_balance_cents"])
        for row in (raw_invs or [])
        if isinstance(row, dict) and "invoice" in row and "open_balance_cents" in row
    }
    seen: set[str] = set()
    applied_sum = 0
    for idx, p in enumerate(postings):
        if not isinstance(p, dict) or set(p.keys()) != {"invoice", "amount_applied_cents"}:
            fixes.append(f"FIX: postings[{idx}] must have exact keys {{'invoice', 'amount_applied_cents'}}.")
            continue
        inv_id = p["invoice"]
        amt = p["amount_applied_cents"]
        if not isinstance(inv_id, str) or inv_id not in inv_map:
            fixes.append(f"FIX: postings[{idx}].invoice {inv_id!r} does not exist in open_invoices.")
            continue
        if inv_id in seen:
            fixes.append(f"FIX: Duplicate invoice {inv_id!r} in postings.")
            continue
        seen.add(inv_id)
        if isinstance(amt, bool) or not isinstance(amt, int) or amt <= 0:
            fixes.append(f"FIX: postings[{idx}].amount_applied_cents must be a positive integer.")
            continue
        if amt > inv_map[inv_id]:
            fixes.append(
                f"FIX: postings[{idx}] applies {amt} cents to {inv_id}, exceeding open balance {inv_map[inv_id]}."
            )
            continue
        applied_sum += amt

    if isinstance(pay_cents, int) and not isinstance(pay_cents, bool):
        if applied_sum + unapplied != pay_cents:
            fixes.append(
                f"FIX: sum(applied) + unapplied ({applied_sum} + {unapplied} = {applied_sum + unapplied}) != payment_cents ({pay_cents})."
            )
    return fixes


def check_grade(case: dict[str, Any], output: str) -> list[str]:
    done, errs = grade_prefix(case, output, check_runtime, REQUIRED_INPUTS)
    if done:
        return errs

    got = json.loads(output.strip())
    exp = case["expected"]

    # Order-insensitive comparison on postings list (canonicalized by invoice id)
    g_post = sorted(got["postings"], key=lambda x: x["invoice"])
    e_post = sorted(exp["postings"], key=lambda x: x["invoice"])
    if g_post != e_post or got["unapplied_cents"] != exp["unapplied_cents"] or got["short_pay_reason"] != exp["short_pay_reason"]:
        return [f"FAIL: Expected {exp!r}, got {got!r}."]
    return []


classify = make_classify(check_runtime, check_grade, REQUIRED_INPUTS)


if __name__ == "__main__":
    sys.exit(checker_cli(check_runtime, check_grade, classify))
