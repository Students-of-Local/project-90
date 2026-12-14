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


def parse(tid, lines):
    cue, pk, dk, keys, _, _ = RULES[tid]
    fields = {}
    active = None
    labels = {
        label.lower(): owner for owner, rule in RULES.items() for label in rule[1:3]
    }
    routes = {
        word.lower(): owner
        for owner, rule in RULES.items()
        for word in (owner, rule[0])
    }
    for line in "\n".join(lines).splitlines():
        line = re.sub(r"^[-*\u2022]+\s*", "", line.strip()).strip()
        if not line:
            continue
        if "<" in line or ">" in line:
            raise ValueError("placeholder")
        key, sep, val = (re.split(r"\s*([:=])\s*", line, maxsplit=1) + ["", ""])[:3]
        key = key.lower()
        word = val if key == "task" else line
        owner = routes.get(word.lower()) or (labels.get(key) if sep else None)
        if owner and owner != tid:
            raise ValueError("set task_id to " + owner)
        if key == "task" or word.lower() in routes:
            continue
        if key in labels and sep:
            active = "settings" if key == pk.lower() else "records"
        elif re.search(r"\|\s*(?:[\w ]*date\s*[:=]\s*)?\d{4}-\d{2}-\d{2}$", line, re.I):
            name, day = line.rsplit("|", 1)
            fields["name"] = re.sub(r"^Entity\s*[:=]\s*", "", name, flags=re.I).strip()
            fields["day"] = day.strip()[-10:]
            continue
        elif key in ("entity", "date", "release date") and sep:
            active = "name" if key == "entity" else "day"
        elif key in keys.lower().split() and sep == "=":
            active, val = "settings", line
        elif "|" in line:
            active, val = "records", line
        elif active in ("settings", "records") and fields[active].endswith((";", ",")):
            val = line
        elif not sep or not val:
            continue
        else:
            raise ValueError("unknown label")
        previous = fields.get(active, "")
        if previous and not previous.endswith((";", ",")):
            previous += ";"
        fields[active] = (previous + val).replace(",", ";")
    return fields["name"], fields["day"], fields["settings"], fields["records"]


def _solve_process(p, r, rows):
    """Production weight log: kg units to gramsEach kgPerHour."""
    for _, a, b in rows:
        yield q(a * 1000 / b), q(a * 60 / p)


def _solve_packing(p, r, rows):
    """Baking order quantities: ordered ready to trays ovenRuns."""
    for _, a, b in rows:
        yield ceil((a - b) / p), ceil((a - b) / (p * r))


def _solve_gauge(p, r, rows):
    """Machined part inspection: left right to maxError conforms."""
    for _, a, b in rows:
        yield max(abs(a - p), abs(b - p)), max(abs(a - p), abs(b - p)) <= r


def _solve_drawing(p, r, rows):
    """Blueprint setup sequence: sequence offset to lower upper."""
    for _, a, b in rows:
        yield p + b - r, p + b + r


def _solve_optics(p, r, rows):
    """Lens prescription review: sphere cylinder to distanceSE nearSE."""
    for _, a, b in rows:
        yield a + b / 2 + r, a + b / 2 + r + p


def _solve_limits(p, r, rows):
    """Load balance check: kg arm to totalKg withinLimits."""
    mass = sum(v for _, v, w in rows)
    moment = sum(v * w for _, v, w in rows)
    for _, a, b in rows:
        yield mass, mass <= p and moment <= r * mass


def _solve_cruise(p, r, rows):
    """Pilot distance log: nm fuelL to minutes remainingL."""
    used = 0
    for _, a, b in rows:
        used += b
        yield q(60 * a / p), r - used


def _solve_profile(p, r, rows):
    """Flight altitude record: minutes altitudeFt to fuelL ceilingMargin."""
    for _, a, b in rows:
        yield q(a * p / 60), r - b


def _solve_forecast(p, r, rows):
    """Weather route posting: departureMin wind to postedMinute dayOffset."""
    for _, a, b in rows:
        delay = p if b > r else 0
        yield (a + delay) % 1440, (a + delay) // 1440


def _solve_roster(p, r, rows):
    """Crew event log: outMin inMin to blockMin dutyMargin."""
    elapsed = 0
    for _, a, b in rows:
        elapsed += b - a
        yield b - a, r - p - elapsed


def _solve_checklist(p, r, rows):
    """Vehicle equipment check: mechanicalOK emergencyOK to missing ready."""
    for _, a, b in rows:
        yield p + r - a - b, a == p and b == r


def _solve_hours(p, r, rows):
    """Driver hours log: driveMin serviceMin to driveExcess dutyExcess."""
    for _, a, b in rows:
        yield max(0, a - p), max(0, a + b - r)


def _solve_freight(p, r, rows):
    """Lading assignment details: pallets kgEach to loadKg trips."""
    for _, a, b in rows:
        yield a * b, ceil(a / min(r, p // b))


def _solve_reporting(p, r, rows):
    """Vehicle incident report: damage defects to report reasons."""
    for _, a, b in rows:
        yield a >= p or b >= r, int(a >= p) + int(b >= r)


def _solve_review(p, r, rows):
    """Repair inspection report: passed repaired to passPct certified."""
    for _, a, b in rows:
        yield q(100 * (a + b) / p), 100 * (a + b) >= p * r


def _solve_intervals(p, r, rows):
    """Service interval audit: sinceCheck sinceOverhaul to hoursLeft due."""
    for _, a, b in rows:
        yield min(p - a, r - b), a >= p or b >= r


def _solve_evidence(p, r, rows):
    """Airworthiness certificate review: documents openItems to missingDocs decision."""
    for _, a, b in rows:
        yield max(0, p - a), "approve" if a >= p and b <= r else "deny"


def _solve_standards(p, r, rows):
    """Crew training exams: oral written to weakMargin competent."""
    for _, a, b in rows:
        yield min(a - p, b - r), a >= p and b >= r


def _solve_acceptance(p, r, rows):
    """New system tests: failures downtimePct to successPct working."""
    for _, a, b in rows:
        yield q(100 * (p - a) / p), a == 0 and 100 - b >= r


def _solve_labor(p, r, rows):
    """Equipment maintenance costs: minutes parts to laborCost totalCost."""
    for _, a, b in rows:
        yield q(a * p / 60), q(q(a * p / 60) + b * (1 + r / 100))


SOLVERS = {
    "onet-10063-record-production-data-weight-amount": _solve_process,
    "onet-10065-read-orders-quantities-types-products": _solve_packing,
    "onet-10078-measure-inspect-machined-parts-conformance": _solve_gauge,
    "onet-10079-read-orders-blueprints-specified-tolerances": _solve_drawing,
    "onet-10535-examine-prescriptions-orders-broken-used": _solve_optics,
    "onet-10570-check-passenger-cargo-distributions-fuel": _solve_limits,
    "onet-10578-record-log-books-flight-times": _solve_cruise,
    "onet-10600-write-specified-flight-records-flight": _solve_profile,
    "onet-10624-receive-post-weather-flight-plan": _solve_forecast,
    "onet-10625-maintain-flight-event-logs-air": _solve_roster,
    "onet-10636-check-vehicles-mechanical-safety-emergency": _solve_checklist,
    "onet-10637-maintain-logs-working-hours-vehicle": _solve_hours,
    "onet-10643-read-bills-lading-assignment-details": _solve_freight,
    "onet-10644-report-vehicle-defects-accidents-traffic": _solve_reporting,
    "onet-10732-prepare-maintain-detailed-repair-inspection": _solve_review,
    "onet-10734-examine-maintenance-records-flight-logs": _solve_intervals,
    "onet-10741-approve-deny-issuance-certificates-airworthiness": _solve_evidence,
    "onet-10742-analyze-training-programs-conduct-oral": _solve_standards,
    "onet-11628-test-new-they-working-order": _solve_acceptance,
    "onet-11631-maintain-records-equipment-maintenance-repairs": _solve_labor,
}


def render(card):
    if set(card) != {"task_id", "lines"} or not isinstance(card["lines"], list):
        raise ValueError("card")
    tid, lines = card["task_id"], card["lines"]
    if not 2 <= len(lines) <= 16 or not all(isinstance(v, str) for v in lines):
        raise ValueError("lines")
    entity, day, settings, records = parse(tid, lines)
    p, r, rows, raw, values = decode(tid, entity, day, settings, records)
    if RULES[tid][1] == "Drawing":
        rows.sort(key=lambda row: row[1])
        raw.sort(key=lambda row: Decimal(row[1]))
    result = [f"Entity: {entity} | Date: {day}", settings_line(tid, values)]
    for source, pair in zip(raw, SOLVERS[tid](p, r, rows)):
        result.append("|".join(source + [str(v) for v in pair]))
    digest = hashlib.sha256(compact([tid, result]).encode()).hexdigest()[:16]
    return {"task_id": tid, "lines": result + ["proof: " + digest]}


def settings_line(tid, values):
    _, pk, _, keys, fields, outputs = RULES[tid]
    params = "; ".join(k + "=" + values[k] for k in keys.split())
    return f"{pk}: {params} | id {fields} {outputs}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    args = parser.parse_args()
    try:
        card = json.loads(Path(args.input).read_text(), object_pairs_hook=unique)
        print(compact(render(card)))
    except (ValueError, KeyError, TypeError, ArithmeticError, OSError) as exc:
        if str(exc).startswith("set task_id to "):
            print("FIX:", exc)
        else:
            print("FIX: needs_more_data. Copy complete source lines and labels.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
