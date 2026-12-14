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


def source(brief):
    cue, header, settings, records = brief.splitlines()
    p, values = settings.split(": ", 1)
    d, data = records.split(": ", 1)
    matches = [tid for tid, m in TASKS.items() if (p, d) == m[1:3]]
    (tid,) = matches
    if cue != "Task: " + TASKS[tid][0] or not header.startswith("Entity: "):
        raise ValueError
    entity, stamp = header[8:].split(" | Date: ")
    return tid, decode(tid, entity, stamp, values, data)


def runtime(brief, output):
    tid, doc = source(brief)
    entity, day, a, b, rows = doc
    candidate = json.loads(output, object_pairs_hook=unique)
    stamp = day.isoformat()
    answers = ["Entity: " + entity, "Date: " + stamp]
    for row in rows:
        answers.append(RECOMPUTE[tid](a, b, row, rows, day))
    digest = hashlib.sha256(
        compact([tid, entity, stamp, a, b, rows, answers]).encode()
    ).hexdigest()[:16]
    if candidate != {"task_id": tid, "lines": answers + ["proof=" + digest]}:
        raise ValueError
    return candidate, doc


def grade(candidate, doc, hidden):
    tid = candidate["task_id"]
    _, day, a, b, rows = doc
    for row, line in zip(rows, candidate["lines"][2:-1]):
        key, *fields = line.split("|")
        if key != row[0] or not GRADERS[tid](a, b, row, rows, day, fields):
            return False
    return candidate == hidden


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?", choices=["runtime", "grade"])
    parser.add_argument("--mode", choices=["runtime", "grade"])
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.phase or args.mode
    if not phase or (args.mode and args.mode != phase):
        print("FIX: choose one checker phase")
        return 1
    try:
        case = json.loads(Path(args.case).read_text())
        candidate, doc = runtime(case["input"], Path(args.output).read_text())
        if phase == "grade" and not grade(candidate, doc, case["expected"]):
            print("FAIL: verify domain balances and the complete graded payload")
            return 1
    except (ValueError, KeyError, TypeError, ArithmeticError, OSError):
        print(
            "FIX: preserve source labels, entity, date and record IDs and recompute all fields and proof"
        )
        return 1
    print("PASS")
    return 0


def _compute_personnel_forecast(growth, exits, row, rows, day):
    key, current, demand = row
    target = ceil(demand * (100 + growth), 100)
    hires = max(0, target - max(0, current - exits))
    return f"{key}|target={target}|hires={hires}"


def _grade_personnel_forecast(growth, exits, row, rows, day, fields):
    key, current, demand = row
    target = Decimal(fields[0].split("=", 1)[1])
    hires = Decimal(fields[1].split("=", 1)[1])
    return (target - 1) * 100 < demand * (
        100 + growth
    ) <= target * 100 and hires == max(0, target - current + min(current, exits))


def _compute_pay_equity_project(floor, cap, row, rows, day):
    key, rate, hours = row
    raise_by = min(cap, max(0, floor - rate))
    cost = money(raise_by * hours)
    return f"{key}|raise_by={raise_by}|cost={cost}"


def _grade_pay_equity_project(floor, cap, row, rows, day, fields):
    key, rate, hours = row
    raise_by = Decimal(fields[0].split("=", 1)[1])
    cost = Decimal(fields[1].split("=", 1)[1])
    return (
        raise_by == max(0, min(rate + cap, floor) - rate) and cost == raise_by * hours
    )


def _compute_instructor_effectiveness(gain, passmark, row, rows, day):
    key, before, after = row
    change = after - before
    action = "reteach" if after < passmark else "coach" if change < gain else "retain"
    return f"{key}|change={change}|action={action}"


def _grade_instructor_effectiveness(gain, passmark, row, rows, day, fields):
    key, before, after = row
    change = Decimal(fields[0].split("=", 1)[1])
    action = fields[1].split("=", 1)[1]
    return change + before == after and action == (
        "retain"
        if after >= max(passmark, before + gain)
        else "reteach"
        if after < passmark
        else "coach"
    )


def _compute_manual_assembly(perpage, perclip, row, rows, day):
    key, topics, minutes = row
    pages = ceil(topics, perpage)
    clips = ceil(minutes, perclip)
    return f"{key}|pages={pages}|clips={clips}"


def _grade_manual_assembly(perpage, perclip, row, rows, day, fields):
    key, topics, minutes = row
    pages = Decimal(fields[0].split("=", 1)[1])
    clips = Decimal(fields[1].split("=", 1)[1])
    return (pages - 1) * perpage < topics <= pages * perpage and (
        clips - 1
    ) * perclip < minutes <= clips * perclip


def _compute_training_needs(target, batch, row, rows, day):
    key, score, workers = row
    gap = max(0, target - score)
    sessions = ceil(workers, batch) if gap else 0
    return f"{key}|gap={gap}|sessions={sessions}"


def _grade_training_needs(target, batch, row, rows, day, fields):
    key, score, workers = row
    gap = Decimal(fields[0].split("=", 1)[1])
    sessions = Decimal(fields[1].split("=", 1)[1])
    return gap + score == max(target, score) and sessions == (
        (workers + batch - 1) // batch if score < target else 0
    )


def _compute_apprenticeship_compliance(theory, field, row, rows, day):
    key, classroom, practice = row
    missing = max(0, theory - classroom) + max(0, field - practice)
    status = "remedy" if missing else "pass"
    return f"{key}|missing={missing}|status={status}"


def _grade_apprenticeship_compliance(theory, field, row, rows, day, fields):
    key, classroom, practice = row
    missing = Decimal(fields[0].split("=", 1)[1])
    status = fields[1].split("=", 1)[1]
    return missing + min(classroom, theory) + min(
        practice, field
    ) == theory + field and (status == "pass") == (
        classroom >= theory and practice >= field
    )


def _compute_goods_receipt(tolerance, price, row, rows, day):
    key, ordered, received = row
    balance = ordered - received
    variance = money(balance * price)
    review = abs(balance) > tolerance
    return f"{key}|balance={balance}|variance={variance}|review={review}"


def _grade_goods_receipt(tolerance, price, row, rows, day, fields):
    key, ordered, received = row
    balance = Decimal(fields[0].split("=", 1)[1])
    variance = Decimal(fields[1].split("=", 1)[1])
    review = fields[2].split("=", 1)[1] == "True"
    return (
        received + balance == ordered
        and variance + received * price == ordered * price
        and review == (received < ordered - tolerance or received > ordered + tolerance)
    )


def _compute_purchase_requisition(pack, fee, row, rows, day):
    key, needed, unit = row
    units = ceil(needed, pack) * pack
    total = money(units * unit + fee)
    return f"{key}|units={units}|total={total}"


def _grade_purchase_requisition(pack, fee, row, rows, day, fields):
    key, needed, unit = row
    units = Decimal(fields[0].split("=", 1)[1])
    total = Decimal(fields[1].split("=", 1)[1])
    return (
        units % pack == 0
        and units - pack < needed <= units
        and total - fee == units * unit
    )


def _compute_contract_claim(limit, grace, row, rows, day):
    key, contract, billed = row
    allowed = min(limit, contract + grace)
    dispute = money(max(0, billed - allowed))
    return f"{key}|allowed={allowed}|dispute={dispute}"


def _grade_contract_claim(limit, grace, row, rows, day, fields):
    key, contract, billed = row
    allowed = Decimal(fields[0].split("=", 1)[1])
    dispute = Decimal(fields[1].split("=", 1)[1])
    return allowed == min(contract + grace, limit) and dispute == max(
        0, billed - limit, billed - contract - grace
    )


def _compute_purchasing_policy(threshold, quotes, row, rows, day):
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


def _grade_purchasing_policy(threshold, quotes, row, rows, day, fields):
    key, spend, offers = row
    required = Decimal(fields[0].split("=", 1)[1])
    instruction = fields[1].split("=", 1)[1]
    return required == (1 if spend < threshold else quotes) and (
        instruction == "seek_quotes"
    ) == (offers < required)


def _compute_bid_specification(minimum, maxdays, row, rows, day):
    key, quality, days = row
    defects = int(quality < minimum) + int(days > maxdays)
    decision = "revise" if defects else "issue"
    return f"{key}|defects={defects}|decision={decision}"


def _grade_bid_specification(minimum, maxdays, row, rows, day, fields):
    key, quality, days = row
    defects = Decimal(fields[0].split("=", 1)[1])
    decision = fields[1].split("=", 1)[1]
    return defects + int(quality >= minimum) + int(days <= maxdays) == 2 and (
        decision == "issue"
    ) == (defects == 0)


def _compute_board_bid_award(board, minscore, row, rows, day):
    key, price, score = row
    winner = min(
        (r for r in rows if r[2] >= minscore), key=lambda r: (r[1], r[0]), default=None
    )
    route = "decline" if winner != row else "board" if price >= board else "delegate"
    return f"{key}|route={route}"


def _grade_board_bid_award(board, minscore, row, rows, day, fields):
    key, price, score = row
    route = fields[0].split("=", 1)[1]
    return (route != "decline") == (
        score >= minscore
        and all(q < minscore or (price, key) <= (p, k) for k, p, q in rows)
    ) and (route == "board") == (route != "decline" and price >= board)


def _compute_shift_assignment(openhour, length, row, rows, day):
    key, available, until = row
    start = max(openhour, available)
    end = start + length
    duty = "desk" if end <= until and end <= 24 else "unassigned"
    return f"{key}|start={start}|end={end}|duty={duty}"


def _grade_shift_assignment(openhour, length, row, rows, day, fields):
    key, available, until = row
    start = Decimal(fields[0].split("=", 1)[1])
    end = Decimal(fields[1].split("=", 1)[1])
    duty = fields[2].split("=", 1)[1]
    return (
        end - start == length
        and start == max(available, openhour)
        and (duty == "desk") == (start + length <= min(24, until))
    )


def _compute_budget_records(reserve, alert, row, rows, day):
    key, budget, spent = row
    held = money(budget * reserve / Decimal(100))
    free = money(budget - spent - held)
    flag = free < alert
    return f"{key}|held={held}|free={free}|flag={flag}"


def _grade_budget_records(reserve, alert, row, rows, day, fields):
    key, budget, spent = row
    held = Decimal(fields[0].split("=", 1)[1])
    free = Decimal(fields[1].split("=", 1)[1])
    flag = fields[2].split("=", 1)[1] == "True"
    return (
        free + spent + held == budget
        and held == money(Decimal(budget) * reserve / 100)
        and flag == (budget < alert + spent + held)
    )


def _compute_volunteer_quality(minimum, volume, row, rows, day):
    key, cases, errors = row
    quality = money(Decimal(cases - errors) * 100 / cases)
    action = (
        "review" if quality < minimum else "support" if cases < volume else "maintain"
    )
    return f"{key}|quality={quality}|action={action}"


def _grade_volunteer_quality(minimum, volume, row, rows, day, fields):
    key, cases, errors = row
    quality = Decimal(fields[0].split("=", 1)[1])
    action = fields[1].split("=", 1)[1]
    return quality == money(100 - Decimal(errors) * 100 / cases) and (
        action == "maintain"
    ) == (quality >= minimum and cases >= volume)


def _compute_sustainability_schedule(daily, setup, row, rows, day):
    key, offset, days = row
    due = (day + timedelta(days=offset + days)).isoformat()
    budget = money(setup + daily * days)
    return f"{key}|due={due}|budget={budget}"


def _grade_sustainability_schedule(daily, setup, row, rows, day, fields):
    key, offset, days = row
    due = fields[0].split("=", 1)[1]
    budget = Decimal(fields[1].split("=", 1)[1])
    return (
        date.fromisoformat(due) - day
    ).days - offset == days and budget - setup == daily * days


def _compute_environmental_grant(share, ceiling, row, rows, day):
    key, cost, pledged = row
    ask = money(min(ceiling, max(0, cost - pledged), Decimal(cost) * share / 100))
    gap = money(max(0, cost - pledged - ask))
    return f"{key}|ask={ask}|gap={gap}"


def _grade_environmental_grant(share, ceiling, row, rows, day, fields):
    key, cost, pledged = row
    ask = Decimal(fields[0].split("=", 1)[1])
    gap = Decimal(fields[1].split("=", 1)[1])
    return (
        ask <= ceiling
        and ask <= max(0, cost - pledged)
        and gap + ask == max(0, cost - pledged)
    )


def _compute_impact_report(factor, tariff, row, rows, day):
    key, baseline, actual = row
    avoided = (baseline - actual) * factor
    savings = money((baseline - actual) * tariff)
    return f"{key}|avoided={avoided}|savings={savings}"


def _grade_impact_report(factor, tariff, row, rows, day, fields):
    key, baseline, actual = row
    avoided = Decimal(fields[0].split("=", 1)[1])
    savings = Decimal(fields[1].split("=", 1)[1])
    return (
        avoided + actual * factor == baseline * factor
        and savings + actual * tariff == baseline * tariff
    )


def _compute_sustainability_compliance(goal, maxage, row, rows, day):
    key, progress, age = row
    margin = progress - goal
    status = "renew" if age > maxage else "correct" if margin < 0 else "current"
    return f"{key}|margin={margin}|status={status}"


def _grade_sustainability_compliance(goal, maxage, row, rows, day, fields):
    key, progress, age = row
    margin = Decimal(fields[0].split("=", 1)[1])
    status = fields[1].split("=", 1)[1]
    return (
        margin + goal == progress
        and (status == "current") == (age <= maxage and progress >= goal)
        and (status == "renew") == (age > maxage)
    )


def _compute_project_payback(years, funds, row, rows, day):
    key, cost, annual = row
    net = money(annual * years - cost)
    decision = "fund" if net >= 0 and cost <= funds else "defer"
    return f"{key}|net={net}|decision={decision}"


def _grade_project_payback(years, funds, row, rows, day, fields):
    key, cost, annual = row
    net = Decimal(fields[0].split("=", 1)[1])
    decision = fields[1].split("=", 1)[1]
    return net + cost == years * annual and (decision == "fund") == (
        cost <= min(funds, annual * years)
    )


RECOMPUTE = {
    "onet-1000-prepare-personnel-forecast-project-employment": _compute_personnel_forecast,
    "onet-1005-develop-administer-special-projects-areas": _compute_pay_equity_project,
    "onet-1009-evaluate-instructor-performance-effectiveness-trai": _compute_instructor_effectiveness,
    "onet-1013-develop-organize-training-manuals-multimedia": _compute_manual_assembly,
    "onet-1015-analyze-training-needs-develop-new": _compute_training_needs,
    "onet-1016-review-evaluate-training-apprenticeship-programs": _compute_apprenticeship_compliance,
    "onet-1020-maintain-records-goods-ordered-received": _compute_goods_receipt,
    "onet-1022-prepare-process-requisitions-purchase-orders": _compute_purchase_requisition,
    "onet-1025-review-purchase-order-claims-contracts": _compute_contract_claim,
    "onet-1027-develop-implement-purchasing-contract-management": _compute_purchasing_policy,
    "onet-1031-review-evaluate-approve-specifications-issuing": _compute_bid_specification,
    "onet-1033-prepare-bid-awards-requiring-board": _compute_board_bid_award,
    "onet-1106-assign-duties-schedule-shifts": _compute_shift_assignment,
    "onet-1128-prepare-maintain-records-reports-budgets": _compute_budget_records,
    "onet-1130-evaluate-staff-volunteers-programs-quality": _compute_volunteer_quality,
    "onet-15370-create-maintain-sustainability-program-documents": _compute_sustainability_schedule,
    "onet-15371-write-project-proposals-grant-applications": _compute_environmental_grant,
    "onet-15373-write-distribute-financial-environmental-impact": _compute_impact_report,
    "onet-15374-review-sustainability-program-objectives-progress": _compute_sustainability_compliance,
    "onet-15377-evaluate-approve-proposals-sustainability-project": _compute_project_payback,
}

GRADERS = {
    "onet-1000-prepare-personnel-forecast-project-employment": _grade_personnel_forecast,
    "onet-1005-develop-administer-special-projects-areas": _grade_pay_equity_project,
    "onet-1009-evaluate-instructor-performance-effectiveness-trai": _grade_instructor_effectiveness,
    "onet-1013-develop-organize-training-manuals-multimedia": _grade_manual_assembly,
    "onet-1015-analyze-training-needs-develop-new": _grade_training_needs,
    "onet-1016-review-evaluate-training-apprenticeship-programs": _grade_apprenticeship_compliance,
    "onet-1020-maintain-records-goods-ordered-received": _grade_goods_receipt,
    "onet-1022-prepare-process-requisitions-purchase-orders": _grade_purchase_requisition,
    "onet-1025-review-purchase-order-claims-contracts": _grade_contract_claim,
    "onet-1027-develop-implement-purchasing-contract-management": _grade_purchasing_policy,
    "onet-1031-review-evaluate-approve-specifications-issuing": _grade_bid_specification,
    "onet-1033-prepare-bid-awards-requiring-board": _grade_board_bid_award,
    "onet-1106-assign-duties-schedule-shifts": _grade_shift_assignment,
    "onet-1128-prepare-maintain-records-reports-budgets": _grade_budget_records,
    "onet-1130-evaluate-staff-volunteers-programs-quality": _grade_volunteer_quality,
    "onet-15370-create-maintain-sustainability-program-documents": _grade_sustainability_schedule,
    "onet-15371-write-project-proposals-grant-applications": _grade_environmental_grant,
    "onet-15373-write-distribute-financial-environmental-impact": _grade_impact_report,
    "onet-15374-review-sustainability-program-objectives-progress": _grade_sustainability_compliance,
    "onet-15377-evaluate-approve-proposals-sustainability-project": _grade_project_payback,
}

if __name__ == "__main__":
    raise SystemExit(main())
