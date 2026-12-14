"""Operational records. Policy limits are supplied by the brief."""

import argparse
import hashlib
import json
import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from math import ceil
from pathlib import Path


def q(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate field")
    return data


# Cue, settings label, records label, settings, row units, calculated columns.
RULES = {
    "onet-10063-record-production-data-weight-amount": (
        "production weight log",
        "Process",
        "Batches",
        "minutes tempC",
        "kg units",
        "gramsEach kgPerHour",
    ),
    "onet-10065-read-orders-quantities-types-products": (
        "baking order quantities",
        "Packing",
        "Orders",
        "tray ovens",
        "ordered ready",
        "trays ovenRuns",
    ),
    "onet-10078-measure-inspect-machined-parts-conformance": (
        "machined part inspection",
        "Gauge",
        "Parts",
        "nominal tolerance",
        "left right",
        "maxError conforms",
    ),
    "onet-10079-read-orders-blueprints-specified-tolerances": (
        "blueprint setup sequence",
        "Drawing",
        "Steps",
        "base allowance",
        "sequence offset",
        "lower upper",
    ),
    "onet-10535-examine-prescriptions-orders-broken-used": (
        "lens prescription review",
        "Optics",
        "Lenses",
        "addD vertexD",
        "sphere cylinder",
        "distanceSE nearSE",
    ),
    "onet-10570-check-passenger-cargo-distributions-fuel": (
        "load balance check",
        "Limits",
        "Loads",
        "maxKg maxArm",
        "kg arm",
        "totalKg withinLimits",
    ),
    "onet-10578-record-log-books-flight-times": (
        "pilot distance log",
        "Cruise",
        "Legs",
        "knots startL",
        "nm fuelL",
        "minutes remainingL",
    ),
    "onet-10600-write-specified-flight-records-flight": (
        "flight altitude record",
        "Profile",
        "Stages",
        "burnLph ceilingFt",
        "minutes altitudeFt",
        "fuelL ceilingMargin",
    ),
    "onet-10624-receive-post-weather-flight-plan": (
        "weather route posting",
        "Forecast",
        "Routes",
        "delayMin windLimit",
        "departureMin wind",
        "postedMinute dayOffset",
    ),
    "onet-10625-maintain-flight-event-logs-air": (
        "crew event log",
        "Roster",
        "Flights",
        "priorMin limitMin",
        "outMin inMin",
        "blockMin dutyMargin",
    ),
    "onet-10636-check-vehicles-mechanical-safety-emergency": (
        "vehicle equipment check",
        "Checklist",
        "Vehicles",
        "mechanical emergency",
        "mechanicalOK emergencyOK",
        "missing ready",
    ),
    "onet-10637-maintain-logs-working-hours-vehicle": (
        "driver hours log",
        "Hours",
        "Shifts",
        "driveCap dutyCap",
        "driveMin serviceMin",
        "driveExcess dutyExcess",
    ),
    "onet-10643-read-bills-lading-assignment-details": (
        "lading assignment details",
        "Freight",
        "Bills",
        "truckKg slots",
        "pallets kgEach",
        "loadKg trips",
    ),
    "onet-10644-report-vehicle-defects-accidents-traffic": (
        "vehicle incident report",
        "Reporting",
        "Incidents",
        "damageCap defectCap",
        "damage defects",
        "report reasons",
    ),
    "onet-10732-prepare-maintain-detailed-repair-inspection": (
        "repair inspection report",
        "Review",
        "Inspections",
        "sample minimum",
        "passed repaired",
        "passPct certified",
    ),
    "onet-10734-examine-maintenance-records-flight-logs": (
        "service interval audit",
        "Intervals",
        "Engines",
        "checkH overhaulH",
        "sinceCheck sinceOverhaul",
        "hoursLeft due",
    ),
    "onet-10741-approve-deny-issuance-certificates-airworthiness": (
        "airworthiness certificate review",
        "Evidence",
        "Aircraft",
        "required maxOpen",
        "documents openItems",
        "missingDocs decision",
    ),
    "onet-10742-analyze-training-programs-conduct-oral": (
        "crew training exams",
        "Standards",
        "Trainees",
        "oralMin writtenMin",
        "oral written",
        "weakMargin competent",
    ),
    "onet-11628-test-new-they-working-order": (
        "new system tests",
        "Acceptance",
        "Systems",
        "cycles uptime",
        "failures downtimePct",
        "successPct working",
    ),
    "onet-11631-maintain-records-equipment-maintenance-repairs": (
        "equipment maintenance costs",
        "Labor",
        "Repairs",
        "hourly taxPct",
        "minutes parts",
        "laborCost totalCost",
    ),
}


def decode(tid, entity, day, settings, records):
    date.fromisoformat(day)
    if not entity or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        raise ValueError("missing header")
    keys = RULES[tid][3].split()
    pairs = [
        tuple(part.strip() for part in pair.split("=")) for pair in settings.split(";")
    ]
    values = unique(pairs)
    if set(values) != set(keys):
        raise ValueError("missing settings")
    raw = [[v.strip() for v in row.split("|")] for row in records.split(";")]
    if not raw or len({row[0] for row in raw}) != len(raw):
        raise ValueError("missing or repeated record")
    for row in raw:
        if len(row) != 3 or not re.fullmatch(r"[A-Za-z0-9_-]+", row[0]):
            raise ValueError("bad record")
    numbers = list(values.values()) + [v for row in raw for v in row[1:]]
    if not all(re.fullmatch(r"-?[0-9]{1,10}(?:\.[0-9]{1,5})?", n) for n in numbers):
        raise ValueError("invalid number")
    p, r = (Decimal(values[k]) for k in keys)
    rows = [(name, Decimal(a), Decimal(b)) for name, a, b in raw]
    label = RULES[tid][1]
    if p <= 0 or (r < 0 and label != "Optics"):
        raise ValueError("invalid settings")
    if label == "Drawing" and len({a for _, a, _ in rows}) != len(rows):
        raise ValueError("repeated sequence")
    for _, a, b in rows:
        if label != "Optics" and (a < 0 or (b < 0 and label != "Drawing")):
            raise ValueError("negative count")
        if (
            (label == "Process" and not b)
            or (label == "Packing" and (b > a or not r))
            or (label == "Limits" and not a)
            or (label == "Forecast" and a >= 1440)
            or (label == "Roster" and b < a)
            or (label == "Checklist" and (a > p or b > r))
            or (label == "Freight" and (not b or not r or b > p))
            or (label == "Review" and a + b > p)
            or (label == "Standards" and max(a, b, p, r) > 100)
            or (label == "Acceptance" and (a > p or max(b, r) > 100))
        ):
            raise ValueError("invalid record range")
    return p, r, rows, raw, values


def _grade_process(p, r, rows, i, x, y):
    """Production weight log: verify gramsEach kgPerHour."""
    _, a, b = rows[i]
    return x == q(a / b * 1000) and y == q(60 * a / p)


def _grade_packing(p, r, rows, i, x, y):
    """Baking order quantities: verify trays ovenRuns."""
    _, a, b = rows[i]
    return (x - 1) * p < a - b <= x * p and (y - 1) * r < x <= y * r


def _grade_gauge(p, r, rows, i, x, y):
    """Machined part inspection: verify maxError conforms."""
    _, a, b = rows[i]
    return x == max(p - min(a, b), max(a, b) - p) and y == (
        p - r <= min(a, b) <= max(a, b) <= p + r
    )


def _grade_drawing(p, r, rows, i, x, y):
    """Blueprint setup sequence: verify lower upper."""
    _, a, b = rows[i]
    return x + r == p + b == y - r and x <= y


def _grade_optics(p, r, rows, i, x, y):
    """Lens prescription review: verify distanceSE nearSE."""
    _, a, b = rows[i]
    return 2 * (x - a - r) == b and y - x == p


def _grade_limits(p, r, rows, i, x, y):
    """Load balance check: verify totalKg withinLimits."""
    _, a, b = rows[i]
    return x == sum(v for _, v, w in rows) and y == (
        x <= p and sum(v * (w - r) for _, v, w in rows) <= 0
    )


def _grade_cruise(p, r, rows, i, x, y):
    """Pilot distance log: verify minutes remainingL."""
    _, a, b = rows[i]
    return x == q(a / p * 60) and y + sum(v[2] for v in rows[: i + 1]) == r


def _grade_profile(p, r, rows, i, x, y):
    """Flight altitude record: verify fuelL ceilingMargin."""
    _, a, b = rows[i]
    return x == q(p * a / 60) and y + b == r


def _grade_forecast(p, r, rows, i, x, y):
    """Weather route posting: verify postedMinute dayOffset."""
    _, a, b = rows[i]
    return y * 1440 + x == a + p * int(b > r) and 0 <= x < 1440


def _grade_roster(p, r, rows, i, x, y):
    """Crew event log: verify blockMin dutyMargin."""
    _, a, b = rows[i]
    return x + a == b and y + p + sum(w - v for _, v, w in rows[: i + 1]) == r


def _grade_checklist(p, r, rows, i, x, y):
    """Vehicle equipment check: verify missing ready."""
    _, a, b = rows[i]
    return x == (p - a) + (r - b) and y == (x == 0)


def _grade_hours(p, r, rows, i, x, y):
    """Driver hours log: verify driveExcess dutyExcess."""
    _, a, b = rows[i]
    return x == a - min(a, p) and y == a + b - min(a + b, r)


def _grade_freight(p, r, rows, i, x, y):
    """Lading assignment details: verify loadKg trips."""
    _, a, b = rows[i]
    return x == b * a and (y - 1) * min(r, p // b) < a <= y * min(r, p // b)


def _grade_reporting(p, r, rows, i, x, y):
    """Vehicle incident report: verify report reasons."""
    _, a, b = rows[i]
    return x == (y > 0) and y == 2 - int(a < p) - int(b < r)


def _grade_review(p, r, rows, i, x, y):
    """Repair inspection report: verify passPct certified."""
    _, a, b = rows[i]
    return x == q((a + b) * 100 / p) and y == ((a + b) * 100 / p >= r)


def _grade_intervals(p, r, rows, i, x, y):
    """Service interval audit: verify hoursLeft due."""
    _, a, b = rows[i]
    return x == -max(a - p, b - r) and y == (x <= 0)


def _grade_evidence(p, r, rows, i, x, y):
    """Airworthiness certificate review: verify missingDocs decision."""
    _, a, b = rows[i]
    return x == p - min(a, p) and y == ("deny" if x or b > r else "approve")


def _grade_standards(p, r, rows, i, x, y):
    """Crew training exams: verify weakMargin competent."""
    _, a, b = rows[i]
    return x == -max(p - a, r - b) and y == (x >= 0)


def _grade_acceptance(p, r, rows, i, x, y):
    """New system tests: verify successPct working."""
    _, a, b = rows[i]
    return x == q(100 - 100 * a / p) and y == (a == 0 and b <= 100 - r)


def _grade_labor(p, r, rows, i, x, y):
    """Equipment maintenance costs: verify laborCost totalCost."""
    _, a, b = rows[i]
    return x == q(p * a / 60) and y == q(x + b + b * r / 100)


GRADERS = {
    "onet-10063-record-production-data-weight-amount": _grade_process,
    "onet-10065-read-orders-quantities-types-products": _grade_packing,
    "onet-10078-measure-inspect-machined-parts-conformance": _grade_gauge,
    "onet-10079-read-orders-blueprints-specified-tolerances": _grade_drawing,
    "onet-10535-examine-prescriptions-orders-broken-used": _grade_optics,
    "onet-10570-check-passenger-cargo-distributions-fuel": _grade_limits,
    "onet-10578-record-log-books-flight-times": _grade_cruise,
    "onet-10600-write-specified-flight-records-flight": _grade_profile,
    "onet-10624-receive-post-weather-flight-plan": _grade_forecast,
    "onet-10625-maintain-flight-event-logs-air": _grade_roster,
    "onet-10636-check-vehicles-mechanical-safety-emergency": _grade_checklist,
    "onet-10637-maintain-logs-working-hours-vehicle": _grade_hours,
    "onet-10643-read-bills-lading-assignment-details": _grade_freight,
    "onet-10644-report-vehicle-defects-accidents-traffic": _grade_reporting,
    "onet-10732-prepare-maintain-detailed-repair-inspection": _grade_review,
    "onet-10734-examine-maintenance-records-flight-logs": _grade_intervals,
    "onet-10741-approve-deny-issuance-certificates-airworthiness": _grade_evidence,
    "onet-10742-analyze-training-programs-conduct-oral": _grade_standards,
    "onet-11628-test-new-they-working-order": _grade_acceptance,
    "onet-11631-maintain-records-equipment-maintenance-repairs": _grade_labor,
}


def recompute(tid, p, r, rows):
    if tid == "onet-10063-record-production-data-weight-amount":
        return [(q(1000 * a / b), q(60 * a / p)) for i, (_, a, b) in enumerate(rows)]
    if tid == "onet-10065-read-orders-quantities-types-products":
        return [
            (ceil((a - b) / p), ceil(Decimal(ceil((a - b) / p)) / r))
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10078-measure-inspect-machined-parts-conformance":
        return [
            (
                max(p - min(a, b), max(a, b) - p),
                min(a, b) >= p - r and max(a, b) <= p + r,
            )
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10079-read-orders-blueprints-specified-tolerances":
        return [(b + p - r, b + p + r) for i, (_, a, b) in enumerate(rows)]
    if tid == "onet-10535-examine-prescriptions-orders-broken-used":
        return [
            ((2 * a + b) / 2 + r, (2 * a + b) / 2 + r + p)
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10570-check-passenger-cargo-distributions-fuel":
        return [
            (
                sum(v[1] for v in rows),
                sum(v[1] for v in rows) <= p
                and sum(v[1] * (v[2] - r) for v in rows) <= 0,
            )
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10578-record-log-books-flight-times":
        return [
            (q(a * 60 / p), r - sum(v[2] for v in rows[: i + 1]))
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10600-write-specified-flight-records-flight":
        return [(q(p * a / 60), r - b) for i, (_, a, b) in enumerate(rows)]
    if tid == "onet-10624-receive-post-weather-flight-plan":
        return [
            ((a + p * int(b > r)) % 1440, (a + p * int(b > r)) // 1440)
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10625-maintain-flight-event-logs-air":
        return [
            (b - a, r - p - sum(w - v for _, v, w in rows[: i + 1]))
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10636-check-vehicles-mechanical-safety-emergency":
        return [
            ((p - a) + (r - b), (a, b) == (p, r)) for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10637-maintain-logs-working-hours-vehicle":
        return [
            (a - min(a, p), a + b - min(a + b, r)) for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10643-read-bills-lading-assignment-details":
        return [
            (b * a, max(ceil(a / r), ceil(a / (p // b))))
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10644-report-vehicle-defects-accidents-traffic":
        return [
            (not (a < p and b < r), 2 - int(a < p) - int(b < r))
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10732-prepare-maintain-detailed-repair-inspection":
        return [
            (q((b + a) * 100 / p), (b + a) * 100 >= r * p)
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10734-examine-maintenance-records-flight-logs":
        return [
            (-max(a - p, b - r), max(a - p, b - r) >= 0)
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10741-approve-deny-issuance-certificates-airworthiness":
        return [
            (p - min(p, a), "deny" if a < p or b > r else "approve")
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-10742-analyze-training-programs-conduct-oral":
        return [
            (-max(p - a, r - b), min(a - p, b - r) >= 0)
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-11628-test-new-they-working-order":
        return [
            (q((p - a) * 100 / p), not a and b <= 100 - r)
            for i, (_, a, b) in enumerate(rows)
        ]
    if tid == "onet-11631-maintain-records-equipment-maintenance-repairs":
        return [
            (q(p * a / 60), q(q(p * a / 60) + b + b * r / 100))
            for i, (_, a, b) in enumerate(rows)
        ]


def runtime(brief, output):
    task, header, params, data = brief.splitlines()
    pk, settings = params.split(": ", 1)
    dk, records = data.split(": ", 1)
    (tid,) = [key for key, rule in RULES.items() if rule[1:3] == (pk, dk)]
    cue, _, _, keys, fields, outputs = RULES[tid]
    if task != "Task: " + cue or not header.startswith("Entity: "):
        raise ValueError("invalid brief")
    entity, day = header[8:].split(" | Date: ")
    p, r, rows, raw, values = decode(tid, entity, day, settings, records)
    if pk == "Drawing":
        rows.sort(key=lambda item: item[1])
        raw.sort(key=lambda item: Decimal(item[1]))
    pairs = recompute(tid, p, r, rows)
    lines = [header, params + " | id " + fields + " " + outputs]
    for source, (x, y) in zip(raw, pairs):
        lines.append("|".join(source) + f"|{x}|{y}")
    proof = hashlib.sha256(compact([tid, lines]).encode()).hexdigest()[:16]
    lines.append("proof: " + proof)
    if output != compact({"task_id": tid, "lines": lines}):
        raise ValueError("mismatch")
    return tid, p, r, rows, pairs


def grade(case, output, context):
    tid, p, r, rows, pairs = context
    return compact(case["expected"]) == output and all(
        GRADERS[tid](p, r, rows, i, x, y) for i, (x, y) in enumerate(pairs)
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", nargs="?")
    parser.add_argument("--mode")
    parser.add_argument("--case", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    phase = args.mode or args.phase
    try:
        if phase not in ("runtime", "grade") or (
            args.phase and args.mode and args.phase != args.mode
        ):
            raise ValueError("phase")
        case = json.loads(Path(args.case).read_text())
        output = compact(
            json.loads(Path(args.output).read_text(), object_pairs_hook=unique)
        )
        context = runtime(case["input"], output)
        if phase == "grade" and not grade(case, output, context):
            print("FAIL: record reconciliation failed")
            return 1
    except (ValueError, TypeError, KeyError, AttributeError, ArithmeticError, OSError):
        print(
            "FIX: Match the task cue and copy every original line in order without edits."
        )
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
