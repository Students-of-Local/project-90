"""Management records use whole counts and whole currency units.
Monetary results and percentages round to hundredths, half up.
Each task declares its cue, two labels, two settings and two record fields.
"""

import argparse
import hashlib
import json
import re
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

TASKS = {
    "onet-1000-prepare-personnel-forecast-project-employment": (
        "personnel forecast",
        "Staffing",
        "Teams",
        "growth",
        "exits",
        "current",
        "demand",
    ),
    "onet-1005-develop-administer-special-projects-areas": (
        "pay equity project",
        "Equity",
        "Salaries",
        "floor",
        "cap",
        "rate",
        "hours",
    ),
    "onet-1009-evaluate-instructor-performance-effectiveness-trai": (
        "instructor effectiveness",
        "Teaching",
        "Classes",
        "gain",
        "passmark",
        "before",
        "after",
    ),
    "onet-1013-develop-organize-training-manuals-multimedia": (
        "manual assembly",
        "Layout",
        "Modules",
        "perpage",
        "perclip",
        "topics",
        "minutes",
    ),
    "onet-1015-analyze-training-needs-develop-new": (
        "training needs",
        "Learning",
        "Skills",
        "target",
        "batch",
        "score",
        "workers",
    ),
    "onet-1016-review-evaluate-training-apprenticeship-programs": (
        "apprenticeship compliance",
        "Standards",
        "Cohorts",
        "theory",
        "field",
        "classroom",
        "practice",
    ),
    "onet-1020-maintain-records-goods-ordered-received": (
        "goods receipt",
        "Receiving",
        "Shipments",
        "tolerance",
        "price",
        "ordered",
        "received",
    ),
    "onet-1022-prepare-process-requisitions-purchase-orders": (
        "purchase requisition",
        "Ordering",
        "Items",
        "pack",
        "fee",
        "needed",
        "unit",
    ),
    "onet-1025-review-purchase-order-claims-contracts": (
        "contract claim",
        "Claims",
        "Invoices",
        "limit",
        "grace",
        "contract",
        "billed",
    ),
    "onet-1027-develop-implement-purchasing-contract-management": (
        "purchasing policy",
        "Controls",
        "Requests",
        "threshold",
        "quotes",
        "spend",
        "offers",
    ),
    "onet-1031-review-evaluate-approve-specifications-issuing": (
        "bid specification",
        "Criteria",
        "Specs",
        "minimum",
        "maxdays",
        "quality",
        "days",
    ),
    "onet-1033-prepare-bid-awards-requiring-board": (
        "board bid award",
        "Authority",
        "Bids",
        "board",
        "minscore",
        "price",
        "score",
    ),
    "onet-1106-assign-duties-schedule-shifts": (
        "shift assignment",
        "Roster",
        "Workers",
        "openhour",
        "length",
        "available",
        "until",
    ),
    "onet-1128-prepare-maintain-records-reports-budgets": (
        "budget records",
        "Ledger",
        "Accounts",
        "reserve",
        "alert",
        "budget",
        "spent",
    ),
    "onet-1130-evaluate-staff-volunteers-programs-quality": (
        "volunteer quality",
        "Service",
        "Crews",
        "minimum",
        "volume",
        "cases",
        "errors",
    ),
    "onet-15370-create-maintain-sustainability-program-documents": (
        "sustainability schedule",
        "Planning",
        "Milestones",
        "daily",
        "setup",
        "offset",
        "days",
    ),
    "onet-15371-write-project-proposals-grant-applications": (
        "environmental grant",
        "Funding",
        "Initiatives",
        "share",
        "ceiling",
        "cost",
        "pledged",
    ),
    "onet-15373-write-distribute-financial-environmental-impact": (
        "impact report",
        "Carbon",
        "Sites",
        "factor",
        "tariff",
        "baseline",
        "actual",
    ),
    "onet-15374-review-sustainability-program-objectives-progress": (
        "sustainability compliance",
        "Targets",
        "Audits",
        "goal",
        "maxage",
        "progress",
        "age",
    ),
    "onet-15377-evaluate-approve-proposals-sustainability-project": (
        "project payback",
        "Investment",
        "Proposals",
        "years",
        "funds",
        "cost",
        "annual",
    ),
}


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def money(value):
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def ceil(n, d):
    return (n + d - 1) // d


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def number(value):
    if not re.fullmatch(r"[0-9]{1,9}", value):
        raise ValueError
    return int(value)


def decode(tid, entity, stamp, settings, records):
    _, _, _, first, second, _, _ = TASKS[tid]
    if not entity or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", stamp):
        raise ValueError
    day = date.fromisoformat(stamp)
    params = unique(
        [[x.strip() for x in pair.split("=")] for pair in re.split("[;,]", settings)]
    )
    if set(params) != {first, second}:
        raise ValueError
    a, b = number(params[first]), number(params[second])
    if (
        (first == "perpage" and not a)
        or (second in {"perclip", "batch", "length"} and not b)
        or (first == "pack" and not a)
    ):
        raise ValueError
    rows = []
    for record in re.split("[;,]", records):
        key, x, y = [v.strip() for v in record.split("|")]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", key) or any(r[0] == key for r in rows):
            raise ValueError
        left, right = number(x), number(y)
        if first == "minimum" and second == "volume" and (not left or right > left):
            raise ValueError
        rows.append((key, left, right))
    if not 1 <= len(rows) <= 13:
        raise ValueError
    return entity, day, a, b, rows


class Misroute(ValueError):
    pass


def parse(tid, lines):
    if (
        not isinstance(lines, list)
        or not 2 <= len(lines) <= 16
        or not all(isinstance(x, str) for x in lines)
    ):
        raise ValueError
    labels = {
        label.lower(): (task, kind)
        for task, spec in TASKS.items()
        for label, kind in zip(spec[1:3], ("params", "data"))
    }
    cues = {
        alias: task
        for task, spec in TASKS.items()
        for alias in (spec[0], spec[0].replace(" ", "-"), task)
    }
    fields = {}
    last = None

    def put(key, value):
        if key in fields:
            raise ValueError
        fields[key] = value.strip()

    for raw in "\n".join(lines).splitlines():
        line = re.sub(r"^(?:[-*•]\s*)+", "", raw.strip()).strip()
        if not line:
            continue
        if "<" in line or ">" in line:
            raise ValueError
        match = re.fullmatch(r"([\w ]+?)\s*[:=]\s*(.*)", line)
        head, value = (match[1].lower(), match[2]) if match else ("", line)
        if head in labels:
            owner, last = labels[head]
            if owner != tid:
                raise Misroute(owner)
            if value:
                put(last, value)
            continue
        if head == "task" or line.lower() in cues:
            owner = cues.get(value.lower())
            if owner and owner != tid:
                raise Misroute(owner)
            continue
        if head in ("date", "release date"):
            put("date", value)
            continue
        header = re.fullmatch(
            r"([^|]+)\s*\|\s*(?:(?:release )?date\s*[:=]\s*)?(\d{4}-\d\d-\d\d)",
            value if head == "entity" else line,
            re.I,
        )
        if header:
            put("entity", header[1])
            put("date", header[2])
            continue
        if head == "entity":
            put("entity", value)
            continue
        if re.match(r"^\w+\s*=", line):
            kind = "params"
        elif "|" in line:
            kind = "data"
        elif last and fields.get(last, "").endswith((";", ",")) and not match:
            kind = last
        else:
            continue
        if kind in fields:
            sep = "" if fields[kind].endswith((";", ",")) else ";"
            fields[kind] += sep + line
        else:
            put(kind, line)
        last = kind
    return decode(
        tid, fields["entity"], fields["date"], fields["params"], fields["data"]
    )


def render(card):
    if set(card) != {"task_id", "lines"}:
        raise ValueError
    tid = card["task_id"]
    entity, day, a, b, rows = parse(tid, card["lines"])
    lines = ["Entity: " + entity, "Date: " + day.isoformat()]
    for row in rows:
        lines.append(SOLVERS[tid](a, b, row, rows, day))
    proof = hashlib.sha256(
        compact([tid, entity, day.isoformat(), a, b, rows, lines]).encode()
    ).hexdigest()[:16]
    return {"task_id": tid, "lines": lines + ["proof=" + proof]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        print(
            compact(
                render(
                    json.loads(Path(args.input).read_text(), object_pairs_hook=unique)
                )
            )
        )
    except Misroute as exc:
        print("FIX: set task_id to " + str(exc))
        return 1
    except (ValueError, TypeError, KeyError, ArithmeticError, OSError):
        print(
            "FIX: needs_more_data - copy the original labels, settings and complete records"
        )
        return 1
    return 0


def _solve_personnel_forecast(growth, exits, row, rows, day):
    key, current, demand = row
    target = ceil(demand * (100 + growth), 100)
    hires = max(0, target - max(0, current - exits))
    return f"{key}|target={target}|hires={hires}"


def _solve_pay_equity_project(floor, cap, row, rows, day):
    key, rate, hours = row
    raise_by = min(cap, max(0, floor - rate))
    cost = money(raise_by * hours)
    return f"{key}|raise_by={raise_by}|cost={cost}"


def _solve_instructor_effectiveness(gain, passmark, row, rows, day):
    key, before, after = row
    change = after - before
    action = "reteach" if after < passmark else "coach" if change < gain else "retain"
    return f"{key}|change={change}|action={action}"


def _solve_manual_assembly(perpage, perclip, row, rows, day):
    key, topics, minutes = row
    pages = ceil(topics, perpage)
    clips = ceil(minutes, perclip)
    return f"{key}|pages={pages}|clips={clips}"


def _solve_training_needs(target, batch, row, rows, day):
    key, score, workers = row
    gap = max(0, target - score)
    sessions = ceil(workers, batch) if gap else 0
    return f"{key}|gap={gap}|sessions={sessions}"


def _solve_apprenticeship_compliance(theory, field, row, rows, day):
    key, classroom, practice = row
    missing = max(0, theory - classroom) + max(0, field - practice)
    status = "remedy" if missing else "pass"
    return f"{key}|missing={missing}|status={status}"


def _solve_goods_receipt(tolerance, price, row, rows, day):
    key, ordered, received = row
    balance = ordered - received
    variance = money(balance * price)
    review = abs(balance) > tolerance
    return f"{key}|balance={balance}|variance={variance}|review={review}"


def _solve_purchase_requisition(pack, fee, row, rows, day):
    key, needed, unit = row
    units = ceil(needed, pack) * pack
    total = money(units * unit + fee)
    return f"{key}|units={units}|total={total}"


def _solve_contract_claim(limit, grace, row, rows, day):
    key, contract, billed = row
    allowed = min(limit, contract + grace)
    dispute = money(max(0, billed - allowed))
    return f"{key}|allowed={allowed}|dispute={dispute}"


def _solve_purchasing_policy(threshold, quotes, row, rows, day):
    key, spend, offers = row
    required = quotes if spend >= threshold else 1
    instruction = (
        "seek_quotes"
        if offers < required
        else "manager"
        if spend >= threshold
        else "buyer"
    )
    return f"{key}|required={required}|instruction={instruction}"


def _solve_bid_specification(minimum, maxdays, row, rows, day):
    key, quality, days = row
    defects = int(quality < minimum) + int(days > maxdays)
    decision = "revise" if defects else "issue"
    return f"{key}|defects={defects}|decision={decision}"


def _solve_board_bid_award(board, minscore, row, rows, day):
    key, price, score = row
    winner = min(
        (r for r in rows if r[2] >= minscore), key=lambda r: (r[1], r[0]), default=None
    )
    route = "decline" if winner != row else "board" if price >= board else "delegate"
    return f"{key}|route={route}"


def _solve_shift_assignment(openhour, length, row, rows, day):
    key, available, until = row
    start = max(openhour, available)
    end = start + length
    duty = "desk" if end <= until and end <= 24 else "unassigned"
    return f"{key}|start={start}|end={end}|duty={duty}"


def _solve_budget_records(reserve, alert, row, rows, day):
    key, budget, spent = row
    held = money(budget * reserve / Decimal(100))
    free = money(budget - spent - held)
    flag = free < alert
    return f"{key}|held={held}|free={free}|flag={flag}"


def _solve_volunteer_quality(minimum, volume, row, rows, day):
    key, cases, errors = row
    quality = money(Decimal(cases - errors) * 100 / cases)
    action = (
        "review" if quality < minimum else "support" if cases < volume else "maintain"
    )
    return f"{key}|quality={quality}|action={action}"


def _solve_sustainability_schedule(daily, setup, row, rows, day):
    key, offset, days = row
    due = (day + timedelta(days=offset + days)).isoformat()
    budget = money(setup + daily * days)
    return f"{key}|due={due}|budget={budget}"


def _solve_environmental_grant(share, ceiling, row, rows, day):
    key, cost, pledged = row
    ask = money(min(ceiling, max(0, cost - pledged), Decimal(cost) * share / 100))
    gap = money(max(0, cost - pledged - ask))
    return f"{key}|ask={ask}|gap={gap}"


def _solve_impact_report(factor, tariff, row, rows, day):
    key, baseline, actual = row
    avoided = (baseline - actual) * factor
    savings = money((baseline - actual) * tariff)
    return f"{key}|avoided={avoided}|savings={savings}"


def _solve_sustainability_compliance(goal, maxage, row, rows, day):
    key, progress, age = row
    margin = progress - goal
    status = "renew" if age > maxage else "correct" if margin < 0 else "current"
    return f"{key}|margin={margin}|status={status}"


def _solve_project_payback(years, funds, row, rows, day):
    key, cost, annual = row
    net = money(annual * years - cost)
    decision = "fund" if net >= 0 and cost <= funds else "defer"
    return f"{key}|net={net}|decision={decision}"


SOLVERS = {
    "onet-1000-prepare-personnel-forecast-project-employment": _solve_personnel_forecast,
    "onet-1005-develop-administer-special-projects-areas": _solve_pay_equity_project,
    "onet-1009-evaluate-instructor-performance-effectiveness-trai": _solve_instructor_effectiveness,
    "onet-1013-develop-organize-training-manuals-multimedia": _solve_manual_assembly,
    "onet-1015-analyze-training-needs-develop-new": _solve_training_needs,
    "onet-1016-review-evaluate-training-apprenticeship-programs": _solve_apprenticeship_compliance,
    "onet-1020-maintain-records-goods-ordered-received": _solve_goods_receipt,
    "onet-1022-prepare-process-requisitions-purchase-orders": _solve_purchase_requisition,
    "onet-1025-review-purchase-order-claims-contracts": _solve_contract_claim,
    "onet-1027-develop-implement-purchasing-contract-management": _solve_purchasing_policy,
    "onet-1031-review-evaluate-approve-specifications-issuing": _solve_bid_specification,
    "onet-1033-prepare-bid-awards-requiring-board": _solve_board_bid_award,
    "onet-1106-assign-duties-schedule-shifts": _solve_shift_assignment,
    "onet-1128-prepare-maintain-records-reports-budgets": _solve_budget_records,
    "onet-1130-evaluate-staff-volunteers-programs-quality": _solve_volunteer_quality,
    "onet-15370-create-maintain-sustainability-program-documents": _solve_sustainability_schedule,
    "onet-15371-write-project-proposals-grant-applications": _solve_environmental_grant,
    "onet-15373-write-distribute-financial-environmental-impact": _solve_impact_report,
    "onet-15374-review-sustainability-program-objectives-progress": _solve_sustainability_compliance,
    "onet-15377-evaluate-approve-proposals-sustainability-project": _solve_project_payback,
}

if __name__ == "__main__":
    raise SystemExit(main())
