#!/usr/bin/env python3
# Development case generator for family s0813 (orthoptic test interpretation).
import argparse
import hashlib
import json
import sys

FAMILY = "s0813"
TESTS = ["npc_break_cm", "distance_deviation_pd", "near_deviation_pd",
         "stereoacuity_arcsec", "va_worse_eye_logmar", "accommodation_amplitude_d"]

CUES = {
    "npc_break_cm": ["near point of convergence", "NPC break", "convergence near point"],
    "distance_deviation_pd": ["cover test at distance", "distance deviation", "prism cover test at 6 m"],
    "near_deviation_pd": ["cover test at near", "near deviation", "prism cover test at 33 cm"],
    "stereoacuity_arcsec": ["stereoacuity", "Titmus stereo", "TNO stereo"],
    "va_worse_eye_logmar": ["visual acuity worse eye", "worse-eye logMAR", "VA (worse eye)"],
    "accommodation_amplitude_d": ["amplitude of accommodation", "push-up amplitude", "accommodative amplitude"],
}
UNITS = {
    "npc_break_cm": "cm", "distance_deviation_pd": "PD", "near_deviation_pd": "PD",
    "stereoacuity_arcsec": "arcsec", "va_worse_eye_logmar": "logMAR",
    "accommodation_amplitude_d": "D",
}


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def fmt_value(test, v):
    if test == "va_worse_eye_logmar":
        return f"{v:.2f}"
    if isinstance(v, float) and v != int(v):
        return f"{v}"
    return str(int(v))


def make_tests(seed, n, count):
    # choose `count` distinct tests
    order = sorted(TESTS, key=lambda t: h(f"{seed}-{n}-ord-{t}"))
    chosen = order[:count]
    out = []
    for t in chosen:
        k = h(f"{seed}-{n}-{t}")
        if t == "npc_break_cm":
            v = [2, 4, 6, 8, 10, 12, 14, 16, 18][k % 9]
        elif t == "distance_deviation_pd":
            v = [-6, -4, -3, -2, -1, 0, 1, 2, 3, 4, 6][k % 11]
        elif t == "near_deviation_pd":
            v = [-5, -3, -1, 0, 1, 2, 4, 6, 8, 10][k % 10]
        elif t == "stereoacuity_arcsec":
            v = [20, 40, 60, 80, 100, 200, 400, 800][k % 8]
        elif t == "va_worse_eye_logmar":
            v = [0.0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.7][k % 8]
        else:
            v = [2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 12.75][k % 10]
        out.append({"test": t, "value": v})
    return out


def render(seed, n, facts, layout):
    pid = facts["patient_id"]
    age = facts["age_years"]
    tests = facts["tests"]
    cue_idx = h(f"{seed}-{n}-cue")
    lines = []
    if layout == 0:
        lines.append(f"Orthoptic assessment record. Patient ID {pid}, age {age} years.")
        for i, t in enumerate(tests):
            name = CUES[t["test"]][(cue_idx + i) % 3]
            lines.append(f"  Line {i+1}: {name} = {fmt_value(t['test'], t['value'])} {UNITS[t['test']]}")
        lines.append("Please interpret each result.")
    elif layout == 1:
        parts = []
        for i, t in enumerate(tests):
            name = CUES[t["test"]][(cue_idx + i + 1) % 3]
            parts.append(f"{name} came out at {fmt_value(t['test'], t['value'])} {UNITS[t['test']]}")
        lines.append(f"Clinic note for {pid} (aged {age}): " + "; ".join(parts) + ".")
    else:
        lines.append("CLINIC PACKET")
        lines.append(f"Doc A - header: record {pid}; age {age} yrs")
        lines.append("Doc B - readings:")
        for i, t in enumerate(tests):
            name = CUES[t["test"]][(cue_idx + i + 2) % 3]
            lines.append(f"  {name}: {fmt_value(t['test'], t['value'])}{UNITS[t['test']]}")
        lines.append("End of packet.")
    return "\n".join(lines)


def build(seed, per_task):
    rows = []
    id_pool = {}
    for n in range(per_task):
        k = h(f"{seed}-{n}")
        pid_choices = ["OR-", "Ward-", "CLN-"]
        prefix = pid_choices[k % 3]
        if prefix == "OR-":
            pid = f"OR-{10000 + (k % 89999)}"
        elif prefix == "Ward-":
            pid = f"Ward-{k % 900 + 100:04d}-{chr(65 + k % 26)}"
        else:
            pid = f"CLN-{k % 90 + 10}-{k % 9000 + 1000:04d}"
        age = 4 + (k % 87)
        count = 1 + (k % 6)
        tests = make_tests(seed, n, count)
        facts = {"patient_id": pid, "age_years": age, "tests": tests}
        layout = k % 3
        text = render(seed, n, facts, layout)
        rid = f"d-s{seed}-t813-{n:02d}"
        rows.append({"id": rid, "sample_no": 813, "input": text, "facts": facts})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for row in build(a.seed, a.per_task):
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
