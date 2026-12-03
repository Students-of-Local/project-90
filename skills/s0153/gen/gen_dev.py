import argparse
import hashlib
import json
import sys

LANES = [
    "Harbor Supply Co", "Northgate Freight", "Cedar Ridge Logistics", "Bluewater Transport",
    "Summit Parcel Works", "Maple Yard Carriers", "Riverbend Haulage", "Ironpine Distribution",
]
MODELS = {
    "estimate": ["estimate", "quote"],
    "forecast": ["forecast", "projection"],
    "maintain": ["update", "maintain", "revise"],
}


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def pick(seed, n, k, options):
    return options[h(seed, n, k) % len(options)]


def build(seed, n):
    model_key = ["estimate", "forecast", "maintain"][h(seed, n, 0) % 3]
    cue = pick(seed, n, 1, MODELS[model_key])
    lane = pick(seed, n, 2, LANES)
    num_legs = 1 + h(seed, n, 3) % 3
    legs = []
    for i in range(num_legs):
        rate_cents = 180 + h(seed, n, 10 + i) % 250
        rate = rate_cents / 100.0
        miles = 120 + h(seed, n, 20 + i) % 900
        loads = 1 + h(seed, n, 30 + i) % 12
        legs.append({"rate_per_mile": rate, "miles": miles, "loads": loads})
    overhead = 500 + (h(seed, n, 40) % 90) * 50

    style = h(seed, n, 50) % 3
    comma = h(seed, n, 51) % 2 == 0

    def money(v):
        s = f"{int(v):,}" if comma else f"{int(v)}"
        return s

    lines = []
    if style == 0:
        lines.append(f"Cost worksheet for {lane}. Task: {cue} the lane cost model.")
        lines.append("Leg | Rate per mile | Miles | Loads")
        for i, lg in enumerate(legs):
            lines.append(f"Leg {i+1} | ${lg['rate_per_mile']:.2f} | {lg['miles']} | {lg['loads']}")
        lines.append(f"Fixed overhead (YTD allocation): ${money(overhead)}")
    elif style == 1:
        parts = []
        for i, lg in enumerate(legs):
            parts.append(f"leg {i+1} runs {lg['miles']} miles at ${lg['rate_per_mile']:.2f} per mile for {lg['loads']} loads")
        lines.append(f"Request from the logistics desk: please {cue} costs for {lane}. " + "; ".join(parts) + f". Fixed overhead for the period is ${money(overhead)}.")
    else:
        lines.append("Packet of dispatch notes.")
        lines.append(f"Note A: account {lane}, {cue} requested.")
        for i, lg in enumerate(legs):
            lines.append(f"Note {chr(66+i)}: lane leg, {lg['loads']} loads of {lg['miles']} miles, rate ${lg['rate_per_mile']:.2f}/mi.")
        lines.append(f"Note Z: overhead charge ${money(overhead)} (fixed).")

    text = "\n".join(lines)
    facts = {
        "lane": lane,
        "model": model_key,
        "lanes": legs,
        "overhead": float(overhead),
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    for n in range(args.per_task):
        text, facts = build(args.seed, n)
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t153-{n:02d}",
            "sample_no": 153,
            "input": text,
            "facts": facts,
        }
        out.append(json.dumps(row))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
