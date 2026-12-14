"""Process bounded numeric review briefs. Each rule names its two record columns."""

import argparse
import hashlib
import json
import re
import sys
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from math import ceil
from pathlib import Path


def money(value):
    return str(Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def day(d, offset):
    return (date.fromisoformat(d) + timedelta(days=int(offset))).isoformat()


def compact(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("remove duplicate keys")
    return result


def number(raw):
    if not re.fullmatch(r"[0-9]{1,9}", raw):
        raise ValueError("use nonnegative whole units")
    return Decimal(raw)


def parse(lines):
    cue, header, params, records = lines
    (task,) = [
        tid
        for tid, (label, pk, rk, *_) in RULES.items()
        if params.startswith(pk + ": ") and records.startswith(rk + ": ")
    ]
    label, pk, rk, keys, *_ = RULES[task]
    if cue != "Task: " + label or not header.startswith("Entity: "):
        raise ValueError
    entity, d = header[8:].split(" | Date: ")
    date.fromisoformat(d)
    pairs = unique([pair.split("=") for pair in params.split(": ", 1)[1].split("; ")])
    if set(pairs) != set(keys) or not entity:
        raise ValueError
    rows = []
    for record in records.split(": ", 1)[1].split("; "):
        rid, a, b = record.split("|")
        if not re.fullmatch("[A-Za-z0-9_-]+", rid) or any(
            old[0] == rid for old in rows
        ):
            raise ValueError
        rows.append((rid, number(a), number(b)))
    return task, entity, d, tuple(number(pairs[k]) for k in keys), rows


def compute(doc):
    task, entity, d, params, rows = doc
    names, rule = RULES[task][-2:]
    lines = [f"Entity: {entity}", f"Date: {d}"]
    records = []
    for rid, a, b in rows:
        first, second = rule(d, *params, a, b)
        lines.append(f"{rid}|{names[0]}={first}|{names[1]}={second}")
        records.append([rid, str(a), str(b)])
    data = [task, entity, d, [str(params[0]), str(params[1])], records, lines]
    digest = hashlib.sha256(compact(data).encode()).hexdigest()
    return dict(task_id=task, lines=lines + ["proof=" + digest[:16]])


def _recompute_violation_notices(d, x, y, a, b):
    """Parameters: limit repeats. Record: reading prior."""
    return max(0, a - x), "clear" if a <= x else "hearing" if b >= y else "notice"


def _recompute_permit_validity(d, x, y, a, b):
    """Parameters: renew days. Record: remaining age."""
    return day(
        d, a - x
    ), "expired" if a == 0 else "audit" if b > y else "renew" if a <= x else "valid"


def _recompute_inspection_archive(d, x, y, a, b):
    """Parameters: retain pages. Record: age filed."""
    return max(
        y - b, 0
    ), "complete_file" if b < y else "archive" if a >= x else "retain"


def _recompute_custody_report(d, x, y, a, b):
    """Parameters: copies seals. Record: transfers intact."""
    return (a + 1) * x, max(0, y - b)


def _recompute_violation_followup(d, x, y, a, b):
    """Parameters: grace reports. Record: daysPastDue filed."""
    return max(0, a - x), "close" if b >= y else "escalate" if a > x else "remind"


def _recompute_pretreatment_limits(d, x, y, a, b):
    """Parameters: state local. Record: incoming removed."""
    return max(a - b, 0), max(0, a - b - min(x, y))


def _recompute_product_registration(d, x, y, a, b):
    """Parameters: maxPct forms. Record: hazardPct submitted."""
    return max(0, y - b), "restrict" if a > x else "request" if b < y else "register"


def _recompute_selection_statistics(d, x, y, a, b):
    """Parameters: reference ratio. Record: selected applicants."""
    return money(100 * a / b), "review" if 10000 * a < x * y * b else "monitor"


def _recompute_opportunity_clauses(d, x, y, a, b):
    """Parameters: threshold required. Record: value present."""
    return max(0, y - b) if a >= x else 0, "amend" if a >= x and b < y else "file"


def _recompute_proposal_pricing(d, x, y, a, b):
    """Parameters: markup freight. Record: cost bid."""
    return money(a * (100 + x) / 100 + y), money(max(0, b - a * (100 + x) / 100 - y))


def _recompute_shipment_delays(d, x, y, a, b):
    """Parameters: transit grace. Record: elapsed outstanding."""
    return day(d, x - a), "received" if not b else "trace" if a > x + y else "track"


def _recompute_contract_performance(d, x, y, a, b):
    """Parameters: target credit. Record: onTime total."""
    return max(0, ceil(b * x / 100) - a), max(0, ceil(b * x / 100) - a) * y


def _recompute_purchase_ledger(d, x, y, a, b):
    """Parameters: discount fee. Record: units unitCost."""
    return money(a * b), money(a * b * (100 - x) / 100 + y)


def _recompute_catalog_sourcing(d, x, y, a, b):
    """Parameters: budget deadline. Record: price lead."""
    return money(x - a), "shortlist" if a <= x and b <= y else "skip"


def _recompute_stock_replenishment(d, x, y, a, b):
    """Parameters: lead reserve. Record: daily stock."""
    return a * x + y, max(0, a * x + y - b)


def _recompute_specification_tolerances(d, x, y, a, b):
    """Parameters: nominal tolerance. Record: low high."""
    return max(0, x - y - a), max(0, b - x - y)


def _recompute_market_pressure(d, x, y, a, b):
    """Parameters: buffer trigger. Record: demand supply."""
    return ceil(a * (100 + x) / 100) - b, "alert" if a * (100 + x) > b * (
        100 + y
    ) else "watch"


def _recompute_event_capacity(d, x, y, a, b):
    """Parameters: capacity staff. Record: guests crew."""
    return max(0, a + b - x), max(0, y - b)


def _recompute_event_bill_review(d, x, y, a, b):
    """Parameters: rate tax. Record: hours billed."""
    return money(b - Decimal(money(a * x * (100 + y) / 100))), "approve" if money(
        b
    ) == money(a * x * (100 + y) / 100) else "query"


def _recompute_event_balances(d, x, y, a, b):
    """Parameters: fixed perGuest. Record: guests paid."""
    return money(x + a * y), money(x + a * y - b)


RULES = {
    "onet-10829-nature-code-violations-actions-taken": (
        "violation notices",
        "NoticeRules",
        "Findings",
        ["limit", "repeats"],
        ["reading", "prior"],
        ["excess", "action"],
        _recompute_violation_notices,
    ),
    "onet-10830-examine-permits-licenses-applications-records": (
        "permit validity",
        "LicenseTerms",
        "Permits",
        ["renew", "days"],
        ["remaining", "age"],
        ["renewBy", "status"],
        _recompute_permit_validity,
    ),
    "onet-10831-prepare-organize-maintain-inspection-records": (
        "inspection archive",
        "FilePolicy",
        "Inspections",
        ["retain", "pages"],
        ["age", "filed"],
        ["missing", "disposition"],
        _recompute_inspection_archive,
    ),
    "onet-10833-prepare-written-oral-tabular-graphic": (
        "custody report",
        "ChainPolicy",
        "Samples",
        ["copies", "seals"],
        ["transfers", "intact"],
        ["documents", "sealGap"],
        _recompute_custody_report,
    ),
    "onet-10834-monitor-follow-actions-cases-violations": (
        "violation followup",
        "ReviewWindow",
        "Cases",
        ["grace", "reports"],
        ["daysPastDue", "filed"],
        ["lateDays", "next"],
        _recompute_violation_followup,
    ),
    "onet-10846-analyze-implement-state-federal-local": (
        "pretreatment limits",
        "WaterRules",
        "Outfalls",
        ["state", "local"],
        ["incoming", "removed"],
        ["effluent", "reductionNeeded"],
        _recompute_pretreatment_limits,
    ),
    "onet-10848-review-evaluate-applications-registration-product": (
        "product registration",
        "RegistryRules",
        "Products",
        ["maxPct", "forms"],
        ["hazardPct", "submitted"],
        ["formsDue", "decision"],
        _recompute_product_registration,
    ),
    "onet-10870-prepare-reports-selection-survey-statistics": (
        "selection statistics",
        "SurveyTargets",
        "Groups",
        ["reference", "ratio"],
        ["selected", "applicants"],
        ["rate", "recommendation"],
        _recompute_selection_statistics,
    ),
    "onet-10873-review-company-contracts-actions-required": (
        "opportunity clauses",
        "ClauseTerms",
        "Contracts",
        ["threshold", "required"],
        ["value", "present"],
        ["addClauses", "action"],
        _recompute_opportunity_clauses,
    ),
    "onet-1145-analyze-price-proposals-financial-reports": (
        "proposal pricing",
        "PricePolicy",
        "Quotes",
        ["markup", "freight"],
        ["cost", "bid"],
        ["ceiling", "overage"],
        _recompute_proposal_pricing,
    ),
    "onet-1148-monitor-shipments-goods-come-time": (
        "shipment delays",
        "FreightTerms",
        "Loads",
        ["transit", "grace"],
        ["elapsed", "outstanding"],
        ["due", "action"],
        _recompute_shipment_delays,
    ),
    "onet-1150-evaluate-monitor-contract-performance-compliance": (
        "contract performance",
        "ServiceTerms",
        "Vendors",
        ["target", "credit"],
        ["onTime", "total"],
        ["shortfall", "credits"],
        _recompute_contract_performance,
    ),
    "onet-1151-maintain-review-computerized-manual-records": (
        "purchase ledger",
        "OrderTerms",
        "Receipts",
        ["discount", "fee"],
        ["units", "unitCost"],
        ["gross", "net"],
        _recompute_purchase_ledger,
    ),
    "onet-1152-review-catalogs-industry-periodicals-directories": (
        "catalog sourcing",
        "SearchLimits",
        "Listings",
        ["budget", "deadline"],
        ["price", "lead"],
        ["headroom", "fit"],
        _recompute_catalog_sourcing,
    ),
    "onet-1153-study-sales-records-inventory-levels": (
        "stock replenishment",
        "StockPolicy",
        "Items",
        ["lead", "reserve"],
        ["daily", "stock"],
        ["reorderPoint", "buy"],
        _recompute_stock_replenishment,
    ),
    "onet-1157-write-review-product-specifications-maintaining": (
        "specification tolerances",
        "DesignLimits",
        "Parts",
        ["nominal", "tolerance"],
        ["low", "high"],
        ["below", "above"],
        _recompute_specification_tolerances,
    ),
    "onet-1158-monitor-changes-affecting-supply-demand": (
        "market pressure",
        "MarketRules",
        "Markets",
        ["buffer", "trigger"],
        ["demand", "supply"],
        ["gap", "signal"],
        _recompute_market_pressure,
    ),
    "onet-1210-monitor-event-compliance-applicable-regulations": (
        "event capacity",
        "VenueLimits",
        "Sessions",
        ["capacity", "staff"],
        ["guests", "crew"],
        ["overflow", "staffingGap"],
        _recompute_event_capacity,
    ),
    "onet-1212-review-event-bills-accuracy-approve": (
        "event bill review",
        "InvoiceTerms",
        "Bills",
        ["rate", "tax"],
        ["hours", "billed"],
        ["variance", "decision"],
        _recompute_event_bill_review,
    ),
    "onet-1217-maintain-records-event-aspects-financial": (
        "event balances",
        "BudgetTerms",
        "Events",
        ["fixed", "perGuest"],
        ["guests", "paid"],
        ["budget", "balance"],
        _recompute_event_balances,
    ),
}


def runtime(brief, output):
    doc = parse(brief.splitlines())
    candidate = json.loads(output, object_pairs_hook=unique)
    if candidate != compute(doc):
        raise ValueError
    return doc, candidate


def grade(doc, candidate, expected):
    task, entity, d, params, rows = doc
    for line, (_, a, b) in zip(candidate["lines"][2:-1], rows, strict=True):
        n, s = [field.split("=", 1)[1] for field in line.split("|")[1:]]
        if not GRADERS[task](d, *params, a, b, n, s):
            return False
    return candidate == expected


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--mode")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.phase or args.mode
    try:
        if phase not in ("runtime", "grade") or (args.mode and args.mode != phase):
            raise ValueError
        case = json.loads(Path(args.case).read_text())
        doc, candidate = runtime(case["input"], Path(args.output).read_text())
        if phase == "grade" and not grade(doc, candidate, case["expected"]):
            print("FAIL: verify domain balances and complete payload")
            return 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
        print(
            "FIX: check task selection, source identifiers, row calculations and proof"
        )
        return 1
    print("PASS")
    return 0


def _grade_violation_notices(d, x, y, a, b, n, s):
    return (
        int(n) == max(a - x, 0)
        and (s == "clear") == (a <= x)
        and (s == "hearing") == (a > x and b >= y)
    )


def _grade_permit_validity(d, x, y, a, b, n, s):
    return n == day(d, a - x) and (s == "valid") == (a > x and b <= y)


def _grade_inspection_archive(d, x, y, a, b, n, s):
    return int(n) + min(b, y) == y and (s == "archive") == (b >= y and a >= x)


def _grade_custody_report(d, x, y, a, b, n, s):
    return int(n) == x + a * x and int(s) + min(y, b) == y


def _grade_violation_followup(d, x, y, a, b, n, s):
    return int(n) == a - min(a, x) and (s == "close") == (b >= y)


def _grade_pretreatment_limits(d, x, y, a, b, n, s):
    return int(n) + min(a, b) == a and int(s) == max(0, int(n) - x, int(n) - y)


def _grade_product_registration(d, x, y, a, b, n, s):
    return int(n) == max(y - b, 0) and (s == "register") == (a <= x and b >= y)


def _grade_selection_statistics(d, x, y, a, b, n, s):
    return n == money(a * 100 / b) and (s == "monitor") == (a * 10000 >= b * y * x)


def _grade_opportunity_clauses(d, x, y, a, b, n, s):
    return int(n) == (y - min(b, y) if a >= x else 0) and (s == "amend") == (int(n) > 0)


def _grade_proposal_pricing(d, x, y, a, b, n, s):
    return n == money(a + a * x / 100 + y) and s == money(
        max(0, b - y - a - a * x / 100)
    )


def _grade_shipment_delays(d, x, y, a, b, n, s):
    return n == day(d, x - a) and (s == "trace") == (b > 0 and a - x > y)


def _grade_contract_performance(d, x, y, a, b, n, s):
    return int(n) == ceil(max(0, b * x - 100 * a) / 100) and int(s) == int(n) * y


def _grade_purchase_ledger(d, x, y, a, b, n, s):
    return n == money(b * a) and s == money(a * b + y - a * b * x / 100)


def _grade_catalog_sourcing(d, x, y, a, b, n, s):
    return Decimal(n) + a == x and (s == "skip") == (b > y or a > x)


def _grade_stock_replenishment(d, x, y, a, b, n, s):
    return int(n) - y == a * x and int(s) + min(int(n), b) == int(n)


def _grade_specification_tolerances(d, x, y, a, b, n, s):
    return int(n) == max(0, x - a - y) and int(s) == max(0, b - (x + y))


def _grade_market_pressure(d, x, y, a, b, n, s):
    return int(n) + b == a + ceil(a * x / 100) and (s == "alert") == (
        100 * int(n) > 0 and a * x + 100 * (a - b) > b * y
    )


def _grade_event_capacity(d, x, y, a, b, n, s):
    return int(n) == a + b - min(x, a + b) and int(s) == y - min(y, b)


def _grade_event_bill_review(d, x, y, a, b, n, s):
    return Decimal(n) == b - Decimal(money(a * x + a * x * y / 100)) and (
        s == "approve"
    ) == (Decimal(n) == 0)


def _grade_event_balances(d, x, y, a, b, n, s):
    return Decimal(n) - x == a * y and Decimal(s) + b == Decimal(n)


GRADERS = dict(
    zip(
        RULES,
        [
            _grade_violation_notices,
            _grade_permit_validity,
            _grade_inspection_archive,
            _grade_custody_report,
            _grade_violation_followup,
            _grade_pretreatment_limits,
            _grade_product_registration,
            _grade_selection_statistics,
            _grade_opportunity_clauses,
            _grade_proposal_pricing,
            _grade_shipment_delays,
            _grade_contract_performance,
            _grade_purchase_ledger,
            _grade_catalog_sourcing,
            _grade_stock_replenishment,
            _grade_specification_tolerances,
            _grade_market_pressure,
            _grade_event_capacity,
            _grade_event_bill_review,
            _grade_event_balances,
        ],
        strict=True,
    )
)
if __name__ == "__main__":
    sys.exit(main())
