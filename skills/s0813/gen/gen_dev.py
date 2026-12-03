#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

FAMILY = "s0813"
SAMPLE_NO = 813
TASK_STATEMENT = "Interpret clinical or diagnostic test results."

TESTS = [
    ("Serum Potassium", "mmol/L", 3.5, 5.1),
    ("Hemoglobin A1c", "%", 4.0, 5.6),
    ("Serum Sodium", "mmol/L", 135, 145),
    ("Fasting Glucose", "mg/dL", 70, 99),
    ("Total Cholesterol", "mg/dL", 125, 200),
    ("Serum Creatinine", "mg/dL", 0.6, 1.3),
    ("Hemoglobin", "g/dL", 12.0, 16.0),
    ("White Blood Cell Count", "x10^9/L", 4.0, 11.0),
    ("Platelet Count", "x10^9/L", 150, 400),
    ("TSH", "mIU/L", 0.4, 4.0),
]

CUES = {
    "within": ["within range", "normal", "in range"],
    "below": ["below range", "low", "decreased"],
    "above": ["above range", "high", "elevated"],
}

LAYOUTS = ["table", "prose", "packet"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def fmt_num(x, comma):
    if isinstance(x, float) and x != int(x):
        s = f"{x:.1f}" if abs(x * 10 - round(x * 10)) < 1e-9 else f"{x}"
        return s
    v = int(x)
    if comma and v >= 1000:
        return f"{v:,}"
    return str(v)


def make_row(seed, n):
    idx = h(seed, n) % len(TESTS)
    name, unit, lo, hi = TESTS[idx]
    cat_choice = h(seed, n, "cat") % 3
    cat = ["within", "below", "above"][cat_choice]
    span = hi - lo
    if cat == "within":
        frac = (h(seed, n, "v") % 1000) / 1000.0
        val = lo + span * (0.1 + 0.8 * frac)
    elif cat == "below":
        val = lo - span * (0.05 + (h(seed, n, "v") % 40) / 100.0)
    else:
        val = hi + span * (0.05 + (h(seed, n, "v") % 40) / 100.0)
    val = round(val, 1)
    if isinstance(lo, int) and isinstance(hi, int):
        val = int(round(val))
    if val < 0:
        val = abs(val)
    # exact-boundary edge case for some rows
    if h(seed, n, "edge") % 7 == 0:
        val = hi
        cat = "within"

    comma = h(seed, n, "comma") % 2 == 0
    layout = LAYOUTS[h(seed, n, "layout") % 3]
    cue = CUES[cat][h(seed, n, "cue") % len(CUES[cat])]
    lo_s = fmt_num(lo, comma)
    hi_s = fmt_num(hi, comma)
    val_s = fmt_num(val, comma)
    name_first = h(seed, n, "nf") % 2 == 0

    if layout == "table":
        text = (
            f"Lab Report 2024-{n:03d}\n"
            f"Specimen: venous blood\n"
            f"| Test | Result | Unit | Reference | Flag |\n"
            f"| {name} | {val_s} | {unit} | {lo_s}-{hi_s} | {cue} |\n"
            f"Lab id: LAB-{(h(seed, n, 'id') % 900) + 100}"
        )
    elif layout == "prose":
        if name_first:
            text = (
                f"{name} came back at {val_s} {unit} against a reference interval of "
                f"{lo_s} to {hi_s} {unit}; the report marks it as {cue}."
            )
        else:
            text = (
                f"Per the morning draw, the reading of {val_s} {unit} for the {name} test "
                f"sits against a range of {lo_s} to {hi_s} {unit}, flagged {cue}."
            )
    else:
        text = (
            f"Packet item A: order received for {name}.\n"
            f"Packet item B: measured value {val_s} {unit}; reference limits {lo_s} to {hi_s} {unit}.\n"
            f"Packet item C: interpretation flag reads {cue}."
        )

    facts = {
        "test_name": name,
        "measured_value": float(val) if not float(val).is_integer() else val,
        "unit": unit,
        "range_low": lo,
        "range_high": hi,
        "result_category": cat,
    }
    return {
        "id": f"d-s{seed}-t773-{n:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
