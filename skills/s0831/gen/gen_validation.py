import argparse
import hashlib
import json
import sys

SAMPLE_NO = 831

WALL_POOL = [
    {"label": "IVSd", "ref_low": 6, "ref_high": 10, "unit": "mm", "values": [8, 9, 10, 11, 12, 13, 14]},
    {"label": "LVPWd", "ref_low": 6, "ref_high": 10, "unit": "mm", "values": [7, 8, 9, 10, 11, 12]},
    {"label": "Septum", "ref_low": 0.6, "ref_high": 1.0, "unit": "cm", "values": [0.7, 0.8, 0.9, 1.0, 1.1, 1.2]},
    {"label": "Posterior wall", "ref_low": 0.6, "ref_high": 1.0, "unit": "cm", "values": [0.7, 0.8, 0.9, 1.0, 1.1]},
    {"label": "septum", "ref_low": 6, "ref_high": 10, "unit": "mm", "values": [8, 9, 10, 11, 12]},
    {"label": "posterior wall", "ref_low": 6, "ref_high": 10, "unit": "mm", "values": [7, 8, 9, 10, 11]},
]

CHAMBER_POOL = [
    {"label": "LVIDd", "ref_low": 39, "ref_high": 59, "unit": "mm", "values": [45, 50, 52, 55, 60, 62]},
    {"label": "LVIDs", "ref_low": 2.2, "ref_high": 4.0, "unit": "cm", "values": [1.9, 2.0, 2.5, 3.0, 3.5, 4.1]},
    {"label": "Left Atrium Diameter", "ref_low": 27, "ref_high": 38, "unit": "mm", "values": [30, 35, 38, 40, 42, 45]},
    {"label": "Aortic Root", "ref_low": 2.0, "ref_high": 3.7, "unit": "cm", "values": [2.5, 3.0, 3.1, 3.5, 3.8]},
    {"label": "left atrium diameter", "ref_low": 27, "ref_high": 38, "unit": "mm", "values": [30, 35, 40, 42]},
    {"label": "aortic root", "ref_low": 2.0, "ref_high": 3.7, "unit": "cm", "values": [3.0, 3.1, 3.5, 3.8]},
]

NAMES = ["A. Mercer", "J. Vale", "R. Stone", "M. Hale", "T. Blake", "S. Reed", "K. Park", "L. Shaw", "D. Fox", "N. West"]
INDICATIONS = ["dyspnea", "murmur", "preoperative assessment", "hypertension", "palpitations"]

def digest(seed, n, i):
    return hashlib.sha256(f"{seed}-{n}-{i}".encode()).digest()

def pick_index(d, offset, length, i):
    return (int.from_bytes(d[offset:offset+2], "big") + i) % length

def choose_value(p, d, offset, i):
    vals = p["values"]
    return vals[(int.from_bytes(d[offset:offset+2], "big") + i) % len(vals)]

def make_measurement(p, kind, d, offset, i):
    return {
        "label": p["label"],
        "kind": kind,
        "value": choose_value(p, d, offset, i),
        "ref_low": p["ref_low"],
        "ref_high": p["ref_high"],
        "unit": p["unit"],
    }

def render(template, ms, name, mrn, date, indication):
    wall = [m for m in ms if m["kind"] == "wall_thickness"]
    chamber = [m for m in ms if m["kind"] == "chamber_size"]
    if template == 0:
        lines = [
            "ECHOCARDIOGRAM REPORT",
            f"Patient: {name}    {mrn}    Date: {date}",
            f"Indication: {indication}",
            "",
            "Wall thickness",
            "Parameter | Measurement | Reference",
        ]
        for m in wall:
            lines.append(f"{m['label']} | {m['value']} {m['unit']} | {m['ref_low']}-{m['ref_high']} {m['unit']}")
        lines += ["", "Chamber dimensions", "Parameter | Measurement | Reference"]
        for m in chamber:
            lines.append(f"{m['label']} | {m['value']} {m['unit']} | {m['ref_low']}-{m['ref_high']} {m['unit']}")
        return "\n".join(lines)
    if template == 1:
        lines = [f"Echocardiogram - {date}", f"Patient {name}, {mrn}.", "Wall thickness:"]
        for m in wall:
            lines.append(f"- {m['label']}: {m['value']} {m['unit']} (ref {m['ref_low']}-{m['ref_high']} {m['unit']})")
        lines.append("Chamber dimensions:")
        for m in chamber:
            lines.append(f"- {m['label']}: {m['value']} {m['unit']} (ref {m['ref_low']}-{m['ref_high']} {m['unit']})")
        return "\n".join(lines)
    if template == 2:
        w1, w2 = wall[0], wall[1]
        c1, c2 = chamber[0], chamber[1]
        return (
            f"Cardiology clinic note. {name}, {mrn}, echo on {date}. "
            f"Wall thickness measured at {w1['label']} {w1['value']} {w1['unit']} "
            f"(normal {w1['ref_low']} to {w1['ref_high']} {w1['unit']}) and "
            f"{w2['label']} {w2['value']} {w2['unit']} "
            f"(normal {w2['ref_low']} to {w2['ref_high']} {w2['unit']}). "
            f"Chamber dimensions: {c1['label']} {c1['value']} {c1['unit']} "
            f"(normal {c1['ref_low']} to {c1['ref_high']} {c1['unit']}), "
            f"{c2['label']} {c2['value']} {c2['unit']} "
            f"(normal {c2['ref_low']} to {c2['ref_high']} {c2['unit']})."
        )
    if template == 3:
        lines = ["ECHO MEASUREMENTS", f"{name} | {mrn} | {date}", "Wall thickness"]
        for m in wall:
            lines.append(f"{m['label']}    {m['value']} {m['unit']}    ({m['ref_low']}-{m['ref_high']} {m['unit']})")
        lines.append("Chamber size")
        for m in chamber:
            lines.append(f"{m['label']}    {m['value']} {m['unit']}    ({m['ref_low']}-{m['ref_high']} {m['unit']})")
        return "\n".join(lines)
    lines = [
        "Echocardiogram Report",
        f"Patient: {name}   {mrn}   Date: {date}",
        "Measurements:",
    ]
    lines.append("Wall thickness: " + "; ".join(f"{m['label']} {m['value']} {m['unit']}" for m in wall) + ".")
    lines.append("Chamber dimensions: " + "; ".join(f"{m['label']} {m['value']} {m['unit']}" for m in chamber) + ".")
    lines.append("Reference standards:")
    lines.append("Wall thickness: " + "; ".join(f"{m['label']} {m['ref_low']}-{m['ref_high']} {m['unit']}" for m in wall) + ".")
    lines.append("Chamber dimensions: " + "; ".join(f"{m['label']} {m['ref_low']}-{m['ref_high']} {m['unit']}" for m in chamber) + ".")
    return "\n".join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    n = args.per_task
    for i in range(n):
        d = digest(args.seed, n, i)
        template = (i + int.from_bytes(d[0:2], "big")) % 5
        wi1 = pick_index(d, 2, len(WALL_POOL), i)
        wall1 = WALL_POOL[wi1]
        rem_w = [p for j, p in enumerate(WALL_POOL) if j != wi1]
        wi2 = pick_index(d, 4, len(rem_w), i)
        wall2 = rem_w[wi2]
        ci1 = pick_index(d, 6, len(CHAMBER_POOL), i)
        chamber1 = CHAMBER_POOL[ci1]
        rem_c = [p for j, p in enumerate(CHAMBER_POOL) if j != ci1]
        ci2 = pick_index(d, 8, len(rem_c), i)
        chamber2 = rem_c[ci2]
        m1 = make_measurement(wall1, "wall_thickness", d, 10, i)
        m2 = make_measurement(wall2, "wall_thickness", d, 12, i)
        m3 = make_measurement(chamber1, "chamber_size", d, 14, i)
        m4 = make_measurement(chamber2, "chamber_size", d, 16, i)
        ms = [m1, m2, m3, m4]
        name = NAMES[(int.from_bytes(d[18:20], "big") + i) % len(NAMES)]
        mrn = f"MRN {100000 + i * 1000 + int.from_bytes(d[20:22], 'big') % 1000}"
        year = 2023 + d[22] % 3
        month = 1 + d[23] % 12
        day = 1 + d[24] % 28
        date = f"{year:04d}-{month:02d}-{day:02d}"
        indication = INDICATIONS[(int.from_bytes(d[25:27], "big") + i) % len(INDICATIONS)]
        inp = render(template, ms, name, mrn, date, indication)
        facts = {
            "measurements": [
                {
                    "label": m["label"],
                    "kind": m["kind"],
                    "value": m["value"],
                    "ref_low": m["ref_low"],
                    "ref_high": m["ref_high"],
                }
                for m in ms
            ]
        }
        row = {
            "id": "v-" + d.hex()[:10] + f"-{i:02d}",
            "sample_no": SAMPLE_NO,
            "input": inp,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row, separators=(",", ":")) + "\n")

if __name__ == "__main__":
    main()
