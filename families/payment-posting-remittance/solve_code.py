"""Pure-code baseline solver for payment-posting-remittance.

Handles structured ISO 20022 camt.054 XML (<RfrdDocInf><Nb>) and explicit silent oldest-first allocations;
free-form remittance emails with partial payments, short-pay allocations, or overpayments show model value.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import make_sendback_expected, missing_required_inputs  # noqa: E402

REQUIRED_INPUTS = ["remittance_text", "payment_cents", "open_invoices", "short_pay_reason"]


def solve(case_input: dict[str, Any]) -> str:
    miss = missing_required_inputs(case_input, REQUIRED_INPUTS)
    if miss:
        return json.dumps(make_sendback_expected(miss), sort_keys=True)

    txt = str(case_input["remittance_text"])
    pay = int(case_input["payment_cents"])
    open_invs = list(case_input["open_invoices"])
    sp = str(case_input["short_pay_reason"])
    inv_map = {r["invoice"]: int(r["open_balance_cents"]) for r in open_invs}

    # 1. Structured ISO 20022 camt.054 XML tags
    xml_refs = re.findall(r"<Nb>([^<]+)</Nb>", txt)
    if xml_refs:
        rem = pay
        postings = []
        for inv_id in xml_refs:
            if inv_id in inv_map and rem > 0:
                take = min(rem, inv_map[inv_id])
                postings.append({"invoice": inv_id, "amount_applied_cents": take})
                rem -= take
        return json.dumps(
            {
                "postings": sorted(postings, key=lambda x: x["invoice"]),
                "unapplied_cents": rem,
                "short_pay_reason": None if sp == "not_applicable" else sp,
            },
            sort_keys=True,
        )

    # 2. Silent remittance -> oldest_first company rule
    if "oldest_first" in txt and not re.search(r"\b(?:INV|AR)-\d+\b", txt):
        ordered = sorted(open_invs, key=lambda r: (r["due_date"], r["invoice"]))
        rem = pay
        postings = []
        for inv in ordered:
            if rem <= 0:
                break
            take = min(rem, int(inv["open_balance_cents"]))
            postings.append({"invoice": inv["invoice"], "amount_applied_cents": take})
            rem -= take
        return json.dumps(
            {
                "postings": sorted(postings, key=lambda x: x["invoice"]),
                "unapplied_cents": rem,
                "short_pay_reason": None if sp == "not_applicable" else sp,
            },
            sort_keys=True,
        )

    # Unstructured email prose: naive fallback fails on complex split/short-pay/overpay phrasing
    return json.dumps({"postings": [], "unapplied_cents": pay, "short_pay_reason": None}, sort_keys=True)
