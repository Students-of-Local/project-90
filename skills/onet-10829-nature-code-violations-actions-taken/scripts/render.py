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


def norm(text):
    return re.sub("[^a-z0-9]+", " ", text.lower()).strip()


def parse(lines, task=None):
    if (
        not isinstance(lines, list)
        or not 2 <= len(lines) <= 16
        or not all(isinstance(line, str) for line in lines)
    ):
        raise ValueError("supply an array of brief lines")
    if task is not None and task not in RULES:
        raise ValueError("choose a listed task")
    text = "\n".join(lines).replace("\\n", "\n").replace("\\r", "\n")
    if "<" in text or ">" in text:
        raise ValueError("copy real values")
    fields = {}
    active = None
    signatures = set()
    for raw in text.splitlines():
        line = raw.strip().lstrip("-*#\u2022\u25cf\u25aa ").strip()
        if not line:
            continue
        match = re.match(r"^([^:;|=]+?)\s*[:=]\s*(.*)$", line)
        key, value = (norm(match[1]), match[2].strip()) if match else ("", line)
        if not value:
            continue
        cue = norm(value if key == "task" else line)
        owner = CUES.get(cue)
        if owner or key == "task":
            if owner and task and owner != task:
                raise ValueError("set task_id to " + owner)
            if owner:
                signatures.add(owner)
            continue
        if key in LABELS:
            owner, active = LABELS[key]
            if task and owner != task:
                raise ValueError("set task_id to " + owner)
            signatures.add(owner)
            if active in fields:
                raise ValueError("copy each section once")
            fields[active] = value
            continue
        header = re.fullmatch(
            r"(.+?)\s*\|\s*(?:(?:release )?date\s*[:=]\s*)?(\d{4}-\d\d-\d\d)",
            value if key == "entity" else line,
            re.I,
        )
        if header:
            fields["entity"], fields["date"] = header.groups()
        elif key in ("entity", "date", "release date"):
            fields["entity" if key == "entity" else "date"] = value
        elif "|" in line or "=" in line:
            active = "rows" if "|" in line else "params"
            old = fields.get(active, "").rstrip(" ;,")
            fields[active] = (old + ";" if old else "") + line
        elif active and fields[active].endswith((";", ",")):
            fields[active] += line
    if not task:
        if len(signatures) != 1:
            raise ValueError("use consistent task labels")
        task = signatures.pop()
    entity = fields["entity"].strip()
    d = fields["date"]
    date.fromisoformat(d)
    if not entity or "|" in entity:
        raise ValueError("copy the entity")
    cue, pk, rk, params, columns, outputs, solve = RULES[task]
    pairs = []
    for item in re.split("[;,]", fields["params"].strip(" ;,")):
        name, val = item.split("=", 1)
        pairs.append((name.strip(), number(val.strip())))
    values = unique(pairs)
    if set(values) != set(params):
        raise ValueError("include both named parameters")
    rows = []
    seen = set()
    for item in re.split("[;,]", fields["rows"].strip(" ;,")):
        rid, a, b = map(str.strip, item.split("|"))
        if not re.fullmatch("[A-Za-z0-9_-]+", rid) or rid in seen:
            raise ValueError("copy distinct record IDs")
        seen.add(rid)
        rows.append((rid, number(a), number(b)))
    return task, entity, d, tuple(values[k] for k in params), rows


def compute(doc):
    task, entity, d, params, rows = doc
    names, solve = RULES[task][-2:]
    lines = ["Entity: " + entity, "Date: " + d]
    for rid, a, b in rows:
        result = solve(d, *params, a, b)
        lines.append(
            "|".join(
                [rid] + [k + "=" + str(v) for k, v in zip(names, result, strict=True)]
            )
        )
    payload = [
        task,
        entity,
        d,
        list(map(str, params)),
        [[rid, str(a), str(b)] for rid, a, b in rows],
        lines,
    ]
    proof = hashlib.sha256(compact(payload).encode()).hexdigest()[:16]
    return {"task_id": task, "lines": lines + ["proof=" + proof]}


def _solve_violation_notices(d, x, y, a, b):
    """Parameters: limit repeats. Record: reading prior."""
    return max(0, a - x), "clear" if a <= x else "hearing" if b >= y else "notice"


def _solve_permit_validity(d, x, y, a, b):
    """Parameters: renew days. Record: remaining age."""
    return day(
        d, a - x
    ), "expired" if a == 0 else "audit" if b > y else "renew" if a <= x else "valid"


def _solve_inspection_archive(d, x, y, a, b):
    """Parameters: retain pages. Record: age filed."""
    return max(
        y - b, 0
    ), "complete_file" if b < y else "archive" if a >= x else "retain"


def _solve_custody_report(d, x, y, a, b):
    """Parameters: copies seals. Record: transfers intact."""
    return (a + 1) * x, max(0, y - b)


def _solve_violation_followup(d, x, y, a, b):
    """Parameters: grace reports. Record: daysPastDue filed."""
    return max(0, a - x), "close" if b >= y else "escalate" if a > x else "remind"


def _solve_pretreatment_limits(d, x, y, a, b):
    """Parameters: state local. Record: incoming removed."""
    return max(a - b, 0), max(0, a - b - min(x, y))


def _solve_product_registration(d, x, y, a, b):
    """Parameters: maxPct forms. Record: hazardPct submitted."""
    return max(0, y - b), "restrict" if a > x else "request" if b < y else "register"


def _solve_selection_statistics(d, x, y, a, b):
    """Parameters: reference ratio. Record: selected applicants."""
    return money(100 * a / b), "review" if 10000 * a < x * y * b else "monitor"


def _solve_opportunity_clauses(d, x, y, a, b):
    """Parameters: threshold required. Record: value present."""
    return max(0, y - b) if a >= x else 0, "amend" if a >= x and b < y else "file"


def _solve_proposal_pricing(d, x, y, a, b):
    """Parameters: markup freight. Record: cost bid."""
    return money(a * (100 + x) / 100 + y), money(max(0, b - a * (100 + x) / 100 - y))


def _solve_shipment_delays(d, x, y, a, b):
    """Parameters: transit grace. Record: elapsed outstanding."""
    return day(d, x - a), "received" if not b else "trace" if a > x + y else "track"


def _solve_contract_performance(d, x, y, a, b):
    """Parameters: target credit. Record: onTime total."""
    return max(0, ceil(b * x / 100) - a), max(0, ceil(b * x / 100) - a) * y


def _solve_purchase_ledger(d, x, y, a, b):
    """Parameters: discount fee. Record: units unitCost."""
    return money(a * b), money(a * b * (100 - x) / 100 + y)


def _solve_catalog_sourcing(d, x, y, a, b):
    """Parameters: budget deadline. Record: price lead."""
    return money(x - a), "shortlist" if a <= x and b <= y else "skip"


def _solve_stock_replenishment(d, x, y, a, b):
    """Parameters: lead reserve. Record: daily stock."""
    return a * x + y, max(0, a * x + y - b)


def _solve_specification_tolerances(d, x, y, a, b):
    """Parameters: nominal tolerance. Record: low high."""
    return max(0, x - y - a), max(0, b - x - y)


def _solve_market_pressure(d, x, y, a, b):
    """Parameters: buffer trigger. Record: demand supply."""
    return ceil(a * (100 + x) / 100) - b, "alert" if a * (100 + x) > b * (
        100 + y
    ) else "watch"


def _solve_event_capacity(d, x, y, a, b):
    """Parameters: capacity staff. Record: guests crew."""
    return max(0, a + b - x), max(0, y - b)


def _solve_event_bill_review(d, x, y, a, b):
    """Parameters: rate tax. Record: hours billed."""
    return money(b - Decimal(money(a * x * (100 + y) / 100))), "approve" if money(
        b
    ) == money(a * x * (100 + y) / 100) else "query"


def _solve_event_balances(d, x, y, a, b):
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
        _solve_violation_notices,
    ),
    "onet-10830-examine-permits-licenses-applications-records": (
        "permit validity",
        "LicenseTerms",
        "Permits",
        ["renew", "days"],
        ["remaining", "age"],
        ["renewBy", "status"],
        _solve_permit_validity,
    ),
    "onet-10831-prepare-organize-maintain-inspection-records": (
        "inspection archive",
        "FilePolicy",
        "Inspections",
        ["retain", "pages"],
        ["age", "filed"],
        ["missing", "disposition"],
        _solve_inspection_archive,
    ),
    "onet-10833-prepare-written-oral-tabular-graphic": (
        "custody report",
        "ChainPolicy",
        "Samples",
        ["copies", "seals"],
        ["transfers", "intact"],
        ["documents", "sealGap"],
        _solve_custody_report,
    ),
    "onet-10834-monitor-follow-actions-cases-violations": (
        "violation followup",
        "ReviewWindow",
        "Cases",
        ["grace", "reports"],
        ["daysPastDue", "filed"],
        ["lateDays", "next"],
        _solve_violation_followup,
    ),
    "onet-10846-analyze-implement-state-federal-local": (
        "pretreatment limits",
        "WaterRules",
        "Outfalls",
        ["state", "local"],
        ["incoming", "removed"],
        ["effluent", "reductionNeeded"],
        _solve_pretreatment_limits,
    ),
    "onet-10848-review-evaluate-applications-registration-product": (
        "product registration",
        "RegistryRules",
        "Products",
        ["maxPct", "forms"],
        ["hazardPct", "submitted"],
        ["formsDue", "decision"],
        _solve_product_registration,
    ),
    "onet-10870-prepare-reports-selection-survey-statistics": (
        "selection statistics",
        "SurveyTargets",
        "Groups",
        ["reference", "ratio"],
        ["selected", "applicants"],
        ["rate", "recommendation"],
        _solve_selection_statistics,
    ),
    "onet-10873-review-company-contracts-actions-required": (
        "opportunity clauses",
        "ClauseTerms",
        "Contracts",
        ["threshold", "required"],
        ["value", "present"],
        ["addClauses", "action"],
        _solve_opportunity_clauses,
    ),
    "onet-1145-analyze-price-proposals-financial-reports": (
        "proposal pricing",
        "PricePolicy",
        "Quotes",
        ["markup", "freight"],
        ["cost", "bid"],
        ["ceiling", "overage"],
        _solve_proposal_pricing,
    ),
    "onet-1148-monitor-shipments-goods-come-time": (
        "shipment delays",
        "FreightTerms",
        "Loads",
        ["transit", "grace"],
        ["elapsed", "outstanding"],
        ["due", "action"],
        _solve_shipment_delays,
    ),
    "onet-1150-evaluate-monitor-contract-performance-compliance": (
        "contract performance",
        "ServiceTerms",
        "Vendors",
        ["target", "credit"],
        ["onTime", "total"],
        ["shortfall", "credits"],
        _solve_contract_performance,
    ),
    "onet-1151-maintain-review-computerized-manual-records": (
        "purchase ledger",
        "OrderTerms",
        "Receipts",
        ["discount", "fee"],
        ["units", "unitCost"],
        ["gross", "net"],
        _solve_purchase_ledger,
    ),
    "onet-1152-review-catalogs-industry-periodicals-directories": (
        "catalog sourcing",
        "SearchLimits",
        "Listings",
        ["budget", "deadline"],
        ["price", "lead"],
        ["headroom", "fit"],
        _solve_catalog_sourcing,
    ),
    "onet-1153-study-sales-records-inventory-levels": (
        "stock replenishment",
        "StockPolicy",
        "Items",
        ["lead", "reserve"],
        ["daily", "stock"],
        ["reorderPoint", "buy"],
        _solve_stock_replenishment,
    ),
    "onet-1157-write-review-product-specifications-maintaining": (
        "specification tolerances",
        "DesignLimits",
        "Parts",
        ["nominal", "tolerance"],
        ["low", "high"],
        ["below", "above"],
        _solve_specification_tolerances,
    ),
    "onet-1158-monitor-changes-affecting-supply-demand": (
        "market pressure",
        "MarketRules",
        "Markets",
        ["buffer", "trigger"],
        ["demand", "supply"],
        ["gap", "signal"],
        _solve_market_pressure,
    ),
    "onet-1210-monitor-event-compliance-applicable-regulations": (
        "event capacity",
        "VenueLimits",
        "Sessions",
        ["capacity", "staff"],
        ["guests", "crew"],
        ["overflow", "staffingGap"],
        _solve_event_capacity,
    ),
    "onet-1212-review-event-bills-accuracy-approve": (
        "event bill review",
        "InvoiceTerms",
        "Bills",
        ["rate", "tax"],
        ["hours", "billed"],
        ["variance", "decision"],
        _solve_event_bill_review,
    ),
    "onet-1217-maintain-records-event-aspects-financial": (
        "event balances",
        "BudgetTerms",
        "Events",
        ["fixed", "perGuest"],
        ["guests", "paid"],
        ["budget", "balance"],
        _solve_event_balances,
    ),
}
CUES = {
    norm(label): tid
    for tid, r in RULES.items()
    for label in (tid, r[0], tid.split("-", 2)[2])
}
LABELS = {
    norm(r[i]): (tid, section)
    for tid, r in RULES.items()
    for i, section in ((1, "params"), (2, "rows"))
}


def render(raw):
    card = json.loads(raw, object_pairs_hook=unique)
    if (
        not isinstance(card, dict)
        or set(card) != {"task_id", "lines"}
        or not isinstance(card["task_id"], str)
    ):
        raise ValueError("use only task_id and lines")
    try:
        return compute(parse(card["lines"], card["task_id"]))
    except KeyError:
        return {"task_id": card["task_id"], "lines": ["needs_more_data"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        print(compact(render(Path(args.input).read_text())))
        return 0
    except ValueError as error:
        message = str(error)
        print(
            "FIX: "
            + (
                message
                if message.startswith("set task_id to ")
                else "copy all four brief lines exactly"
            )
        )
    except (OSError, ArithmeticError, TypeError):
        print("FIX: provide a complete valid card")
    return 1


if __name__ == "__main__":
    sys.exit(main())
