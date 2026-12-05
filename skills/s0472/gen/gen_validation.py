import argparse
import hashlib
import json
import datetime
import sys

# ---- facts pools (invented, neutral) ------------------------------------
UNITS = ["V", "A", "ohm", "W"]
UNIT_CUES = {
    "V": ["volt", "V"],
    "A": ["amp", "A"],
    "ohm": ["ohm", "ohms"],
    "W": ["watt", "W"],
}
CHARTS = ["bar", "line", "pie"]
CHART_CUES = {
    "bar": ["bar chart", "bar"],
    "line": ["line chart", "trend"],
    "pie": ["pie chart", "share"],
}

ADJ = ["Relay", "Capacitor", "Inductor", "Sensor", "Actuator", "Motor",
       "Transformer", "Diode", "Regulator", "Oscillator"]
NOUN = ["Coil Resistance", "Winding Continuity", "Supply Ripple",
        "Load Regulation", "Thermal Drift", "Signal Integrity",
        "Contact Resistance", "Insulation Margin", "Gain Stability",
        "Timing Jitter"]
SUF = ["Study", "Report", "Analysis", "Survey", "Characterization"]

SER_PRE = ["Coil Set", "Sample Run", "Test Panel", "Winding Batch",
           "Sensor Array", "Board Rev", "Bench Lot", "Module Group"]
SER_DES = ["A", "B", "C", "Alpha", "Bravo", "Prime", "Main", "Aux",
           "Secondary", "Tertiary"]

TECH = ["R. Osei", "M. Vance", "L. Marsh", "D. Iyer", "S. Fenn",
        "K. Duarte", "A. Novak", "T. Reyes"]

RANGES = {"V": (2.0, 6.0), "A": (0.2, 3.0),
          "ohm": (8.0, 20.0), "W": (5.0, 60.0)}


# ---- deterministic helpers (no random) ----------------------------------
def sha(seed, tag):
    return hashlib.sha256(("%s-%s" % (seed, tag)).encode()).digest()


def seeded_sorted(seed, tag, items):
    return sorted(
        items,
        key=lambda x: hashlib.sha256(("%s-%s-%s" % (seed, tag, x)).encode()).hexdigest(),
    )


def pick(seed, tag, seq):
    return seq[sha(seed, tag)[0] % len(seq)]


def make_readings(seed, n, unit):
    lo, hi = RANGES[unit]
    cnt = 4 + (sha(seed, "%d-cnt" % n)[0] % 3)
    vals = []
    for i in range(cnt):
        h = sha(seed, "%d-num-%d" % (n, i))
        frac = int.from_bytes(h[:4], "big") / 4294967295.0
        vals.append(round(lo + (hi - lo) * frac, 1))
    return vals


def make_date(seed, n):
    base = datetime.date(2025, 1, 1)
    off = int.from_bytes(sha(seed, "%d-date" % n)[:4], "big") % 400
    return (base + datetime.timedelta(days=off)).isoformat()


# ---- document layouts (varied field order / wording) --------------------
def t0(c):
    return (
        "TECHNICAL SERVICES FIELD LOG\n"
        "Project header: %s\n" % c["title"] +
        "Crew bench %s \u00b7 %s \u00b7 technician %s\n\n" % (c["bench"], c["date"], c["tech"]) +
        "Logged %s on the bench meter this shift. Values recorded in %s:\n" % (c["series"], c["unit_cue"]) +
        "%s\n" % c["readings"] +
        "Some of the later samples drifted high; call out the spread in the write-up.\n\n"
        "Deliverable for the design review: the technical report and a %s." % c["chart_cue"]
    )


def t1(c):
    return (
        "MEMO \u2014 DELIVERABLE REQUEST\n"
        "We need a %s plus the technical write-up for %s.\n" % (c["chart_cue"], c["title"]) +
        "Source data follows.\n\n"
        "%s \u2014 measured on bench %s, %s. Meter readings (%s):\n" % (c["series"], c["bench"], c["date"], c["unit_cue"]) +
        "%s\n\n" % c["readings"] +
        "Please reconcile against last week's run before publishing."
    )


def t2(c):
    return (
        "BENCH CHARACTERIZATION WORKSHEET\n"
        "Header title: %s\n" % c["title"] +
        "Series under test: %s\n" % c["series"] +
        "Date / station: %s / %s\n" % (c["date"], c["stn"]) +
        "Instrument note: values captured in %s\n\n" % c["unit_cue"] +
        "Data column:\n%s\n\n" % c["readings"] +
        "Output requested: technical report + %s for the packet." % c["chart_cue"]
    )


def t3(c):
    return (
        "From: bench team\n"
        "Subject: %s\n\n" % c["title"] +
        "Attaching the numbers for %s. We took these on %s at %s, all in %s:\n" % (c["series"], c["date"], c["stn"], c["unit_cue"]) +
        "%s\n\n" % c["readings"] +
        "Can you turn this into the technical report and a %s for the client packet? Thanks." % c["chart_cue"]
    )


def t4(c):
    return (
        "MEASUREMENT RUN LOG \u2014 %s\n" % c["title"] +
        "Run id %s \u00b7 %s \u00b7 operator %s\n\n" % (c["rid"], c["date"], c["tech"]) +
        "Sample series: %s\n" % c["series"] +
        "Each capture below is in %s:\n" % c["unit_cue"] +
        "%s\n" % c["readings"] +
        "Notes: watch the tail values.\n\n"
        "Requested: write-up and a %s showing the distribution." % c["chart_cue"]
    )


def t5(c):
    return (
        "CALIBRATION / VERIFICATION RECORD\n"
        "Title on file: %s\n" % c["title"] +
        "Reference: %s\n" % c["series"] +
        "Performed %s by %s at bench %s.\n\n" % (c["date"], c["tech"], c["bench"]) +
        "As-found values (%s): %s\n\n" % (c["unit_cue"], c["readings"]) +
        "Action: issue the technical report and attach a %s of the results." % c["chart_cue"]
    )


def t6(c):
    return (
        "INCOMING INSPECTION \u2014 %s\n" % c["title"] +
        "Lot reference %s \u00b7 inspected %s \u00b7 inspector %s\n\n" % (c["series"], c["date"], c["tech"]) +
        "Measured quantities logged in %s:\n" % c["unit_cue"] +
        "%s\n\n" % c["readings"] +
        "Please summarize in the technical report and build a %s for the QA packet." % c["chart_cue"]
    )


def t7(c):
    return (
        "COMMISSIONING MEASUREMENT PACKET\n"
        "Facility header: %s\n" % c["title"] +
        "Loop / tag: %s\n" % c["series"] +
        "Date %s, crew %s, panel %s.\n\n" % (c["date"], c["tech"], c["pnl"]) +
        "Field readings taken in %s:\n" % c["unit_cue"] +
        "%s\n\n" % c["readings"] +
        "Deliverables: technical report and a %s for handover." % c["chart_cue"]
    )


TEMPLATES = [t0, t1, t2, t3, t4, t5, t6, t7]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    seed = args.seed
    n_rows = args.per_task
    sample_no = 472

    unit_order = seeded_sorted(seed, "unit", UNITS)
    chart_order = seeded_sorted(seed, "chart", CHARTS)

    title_combos = ["%s %s %s" % (a, nn, s) for a in ADJ for nn in NOUN for s in SUF]
    titles = seeded_sorted(seed, "title", title_combos)[:n_rows]
    series_combos = ["%s %s" % (p, d) for p in SER_PRE for d in SER_DES]
    series_list = seeded_sorted(seed, "series", series_combos)[:n_rows]

    rot = int.from_bytes(sha(seed, "rot")[:4], "big") % len(TEMPLATES)

    for n in range(n_rows):
        unit = unit_order[n % len(unit_order)]
        chart = chart_order[n % len(chart_order)]
        unit_cue = pick(seed, "%d-uc" % n, UNIT_CUES[unit])
        chart_cue = [x for x in CHART_CUES[chart] if x.endswith("chart")][0]

        readings = make_readings(seed, n, unit)
        readings_str = ", ".join("%.1f" % v for v in readings)

        ctx = {
            "title": titles[n],
            "series": series_list[n],
            "unit_cue": unit_cue,
            "readings": readings_str,
            "chart_cue": chart_cue,
            "date": make_date(seed, n),
            "tech": pick(seed, "%d-tech" % n, TECH),
            "bench": "EB-%d" % (1 + sha(seed, "%d-b" % n)[0] % 6),
            "stn": "ST-%02d" % (1 + sha(seed, "%d-s" % n)[0] % 9),
            "rid": "RUN-%d" % (1000 + int.from_bytes(sha(seed, "%d-r" % n)[:3], "big") % 9000),
            "pnl": "PNL-%d" % (1 + sha(seed, "%d-p" % n)[0] % 12),
        }

        text = TEMPLATES[(n + rot) % len(TEMPLATES)](ctx)
        facts = {
            "report_title": titles[n],
            "series_label": series_list[n],
            "unit": unit,
            "readings": readings,
            "chart_type": chart,
        }
        row = {
            "id": "v-t%d-%02d" % (sample_no, n),
            "sample_no": sample_no,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
