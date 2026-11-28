"""Synthetic generator for payment-posting-remittance (ISO 20022 camt.054 + exact cent arithmetic).

Company rule note: when remittance advice is silent on invoice numbers, allocation follows
the declared company policy 'oldest_first' (due_date ASC, invoice ASC) — documented as
reference-checkable in registry/families.json. Short-pays without short_pay_reason trigger
a needs_more_data send-back.
"""
from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from families._common import build_instance, make_sendback_expected, normalize_input_key  # noqa: E402

FAMILY_ID = "payment-posting-remittance"
STANDARD_REF = "ISO 20022 camt.054 (BankToCustomerDebitCreditNotification) + exact cent arithmetic + oldest_first company rule"
SOURCE_URL = "https://www.iso20022.org/iso-20022-message-definitions"
SOURCE_VERSION = "ISO 20022 camt.054.001 (verified catalogue reference, 2026-11-28)"
LICENSE_STR = "Synthetic AR remittance generator (ISO 20022 camt.054 field concepts; no proprietary schemas redistributed)"

SHORT_PAY_REASONS = ["DAMAGED_GOODS", "PRICE_VARIANCE", "EARLY_PAY_DISCOUNT", "SHORT_SHIPMENT"]


def _fmt_usd(cents: int) -> str:
    return f"${cents // 100:,}.{cents % 100:02d}"


def _allocate_oldest_first(open_invoices: list[dict[str, Any]], payment_cents: int) -> tuple[list[dict[str, Any]], int]:
    ordered = sorted(open_invoices, key=lambda r: (r["due_date"], r["invoice"]))
    rem = payment_cents
    postings: list[dict[str, Any]] = []
    for inv in ordered:
        if rem <= 0:
            break
        take = min(rem, int(inv["open_balance_cents"]))
        if take > 0:
            postings.append({"invoice": inv["invoice"], "amount_applied_cents": take})
            rem -= take
    return postings, rem


def generate_split(
    split: str,
    count: int,
    seed: int,
    exclude_norm_inputs: set[str] | None = None,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    used = set(exclude_norm_inputs or set())
    is_sealed = split == "sealed"

    n_incomplete = max(2, round(count * 0.08))
    rows: list[dict[str, Any]] = []
    idx = 0
    attempts = 0

    while len(rows) < count:
        attempts += 1
        if attempts > count * 40:
            raise RuntimeError(f"{FAMILY_ID}: too many attempts for {split}")

        is_inc = len(rows) < n_incomplete
        n_inv = rng.randint(2, 4)
        base_num = rng.randint(5000, 8900) if is_sealed else rng.randint(1000, 4900)
        yr = 2025 if is_sealed else 2026
        prefix = "AR" if is_sealed else "INV"

        open_invs: list[dict[str, Any]] = []
        for k in range(n_inv):
            inv_id = f"{prefix}-{base_num + k * 7}"
            due_m = rng.randint(1, 9)
            due_d = rng.randint(1, 28)
            bal = rng.randint(150, 4500) * 100 + rng.choice([0, 25, 50, 75, 99])
            open_invs.append({"invoice": inv_id, "due_date": f"{yr}-{due_m:02d}-{due_d:02d}", "open_balance_cents": bal})
        # Shuffle order in input so oldest_first must sort by due_date
        rng.shuffle(open_invs)

        if is_inc:
            # Missing short_pay_reason on a short-pay (primary spec case) or missing payment_cents
            if rng.random() < 0.8:
                inv = open_invs[0]
                short_amt = inv["open_balance_cents"] - rng.randint(500, min(5000, inv["open_balance_cents"] - 100))
                txt = (
                    f"Wire advice: paying {_fmt_usd(short_amt)} against {inv['invoice']} (short pay, reason omitted)."
                    if not is_sealed
                    else f"Remittance email: remitted {_fmt_usd(short_amt)} for {inv['invoice']}; deduction code not provided."
                )
                inp: dict[str, Any] = {
                    "remittance_text": txt,
                    "payment_cents": short_amt,
                    "open_invoices": open_invs,
                    "allocation_policy": "oldest_first",
                    "short_pay_reason": None,
                }
                expected: Any = make_sendback_expected(["short_pay_reason"])
            else:
                inp = {
                    "remittance_text": f"Paying {open_invs[0]['invoice']} in full.",
                    "payment_cents": None,
                    "open_invoices": open_invs,
                    "allocation_policy": "oldest_first",
                    "short_pay_reason": "not_applicable",
                }
                expected = make_sendback_expected(["payment_cents"])
            diff = "hard"
        else:
            scenario = rng.choices(["camt054_structured", "email_named", "short_pay_with_reason", "silent_oldest_first", "overpay_unapplied"], weights=[25, 25, 18, 20, 12])[0]
            if scenario == "camt054_structured":
                chosen = rng.sample(open_invs, rng.randint(1, min(2, n_inv)))
                pay = sum(x["open_balance_cents"] for x in chosen)
                refs = "".join(f"<RfrdDocInf><Nb>{x['invoice']}</Nb></RfrdDocInf>" for x in chosen)
                txt = f"<Ntfctn><Ntry><Amt Ccy=\"USD\">{pay/100:.2f}</Amt><RmtInf><Strd>{refs}</Strd></RmtInf></Ntry></Ntfctn>"
                postings = [{"invoice": x["invoice"], "amount_applied_cents": x["open_balance_cents"]} for x in chosen]
                unapp = 0
                sp_in, sp_out = "not_applicable", None
                diff = "easy"
            elif scenario == "email_named":
                c1, c2 = open_invs[0], open_invs[1]
                part2 = rng.randint(1000, c2["open_balance_cents"] - 100)
                pay = c1["open_balance_cents"] + part2
                if not is_sealed:
                    txt = f"Hello AR, we wired {_fmt_usd(pay)} today: settle {c1['invoice']} in full ({_fmt_usd(c1['open_balance_cents'])}) and apply the remaining {_fmt_usd(part2)} to {c2['invoice']}."
                else:
                    txt = f"AP notice: ACH credit of {_fmt_usd(pay)} covers full balance on {c1['invoice']} plus partial payment of {_fmt_usd(part2)} toward {c2['invoice']}."
                postings = [
                    {"invoice": c1["invoice"], "amount_applied_cents": c1["open_balance_cents"]},
                    {"invoice": c2["invoice"], "amount_applied_cents": part2},
                ]
                unapp = 0
                sp_in, sp_out = "not_applicable", None
                diff = "medium"
            elif scenario == "short_pay_with_reason":
                inv = open_invs[0]
                ded = rng.randint(500, min(8000, inv["open_balance_cents"] - 100))
                pay = inv["open_balance_cents"] - ded
                reason = rng.choice(SHORT_PAY_REASONS)
                if not is_sealed:
                    txt = f"Short-pay notice for {inv['invoice']}: paying {_fmt_usd(pay)} after {_fmt_usd(ded)} deduction ({reason})."
                else:
                    txt = f"Remittance for {inv['invoice']}: net wire {_fmt_usd(pay)}, taking {_fmt_usd(ded)} credit under {reason}."
                postings = [{"invoice": inv["invoice"], "amount_applied_cents": pay}]
                unapp = 0
                sp_in, sp_out = reason, reason
                diff = "medium"
            elif scenario == "silent_oldest_first":
                total_open = sum(x["open_balance_cents"] for x in open_invs)
                pay = rng.randint(max(1000, open_invs[0]["open_balance_cents"] // 2), total_open - 100)
                txt = (
                    f"Bank credit camt.054: {_fmt_usd(pay)} received with no invoice reference; apply per oldest_first policy."
                    if not is_sealed
                    else f"Unreferenced ACH receipt {_fmt_usd(pay)} — no invoice list attached; follow oldest_first rule."
                )
                postings, unapp = _allocate_oldest_first(open_invs, pay)
                sp_in, sp_out = "not_applicable", None
                diff = "medium"
            else:
                inv = open_invs[0]
                extra = rng.randint(500, 15000)
                pay = inv["open_balance_cents"] + extra
                txt = (
                    f"Wire of {_fmt_usd(pay)} explicitly designated ONLY for {inv['invoice']}; hold excess on account."
                    if not is_sealed
                    else f"Payment advice: apply {_fmt_usd(pay)} strictly to {inv['invoice']} and leave overpayment unapplied."
                )
                postings = [{"invoice": inv["invoice"], "amount_applied_cents": inv["open_balance_cents"]}]
                unapp = extra
                sp_in, sp_out = "not_applicable", None
                diff = "hard"

            inp = {
                "remittance_text": txt,
                "payment_cents": pay,
                "open_invoices": open_invs,
                "allocation_policy": "oldest_first",
                "short_pay_reason": sp_in,
            }
            expected = {
                "postings": sorted(postings, key=lambda x: x["invoice"]),
                "unapplied_cents": unapp,
                "short_pay_reason": sp_out,
            }

        nk = normalize_input_key(inp)
        if nk in used:
            continue
        used.add(nk)
        idx += 1
        rows.append(
            build_instance(
                family_id=FAMILY_ID,
                split=split,
                idx=idx,
                inp=inp,
                expected=expected,
                incomplete=is_inc,
                difficulty=diff,
                standard_ref=STANDARD_REF,
                generator_path=Path(__file__),
                seed=seed,
                source_url=SOURCE_URL,
                source_version=SOURCE_VERSION,
                license_str=LICENSE_STR,
            )
        )
    return rows
