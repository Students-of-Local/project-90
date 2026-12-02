import argparse
import hashlib
import json
import sys

TECHNICIANS = ["Dana Whitfield", "Marcus Oyelaran", "Priya Natarajan", "Tomasz Wierzbicki", "Ellen Kowalczyk", "Ravi Sundaram", "Helena Brandt", "Joaquin Morales"]
EQUIPMENT = ["Chiller Unit CH-4", "Air Handler AH-17", "Compressor C-220", "Pump Station PS-9", "Rooftop Unit RTU-3", "Boiler B-12", "Conveyor Drive CD-88", "Generator G-05", "Transformer TX-41", "Cooling Tower CT-2"]
WORK_WORDS = {"replaced": ["replaced", "replacement"], "repaired": ["repaired", "repair"]}
SIGN_WORDS = {"signed": ["signed off", "signed by", "signature"], "unsigned": ["unsigned", "not signed", "pending signature"]}


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def make_row(seed, n):
    eq = EQUIPMENT[h(seed, n, "eq") % len(EQUIPMENT)]
    tech = TECHNICIANS[h(seed, n, "tech") % len(TECHNICIANS)]
    work = ["replaced", "repaired"][h(seed, n, "work") % 2]
    sign = ["signed", "unsigned"][h(seed, n, "sign") % 2]
    month = 1 + h(seed, n, "m") % 12
    day = 1 + h(seed, n, "d") % 28
    date = f"2026-{month:02d}-{day:02d}"
    wword = WORK_WORDS[work][h(seed, n, "ww") % 2]
    sword = SIGN_WORDS[sign][h(seed, n, "sw") % 2]
    style = h(seed, n, "style") % 3
    cost = 1000 + h(seed, n, "cost") % 90000
    cost_s = f"{cost:,}" if h(seed, n, "comma") % 2 else str(cost)
    if style == 0:
        text = (f"Work order log entry. Equipment {eq} was {wword} on {date} by technician {tech}. "
                f"Labor and parts subtotal {cost_s} dollars. Overhaul document status: {sword}.")
    elif style == 1:
        text = (f"{tech} logged the overhaul record for {eq}. Work completed {date}; "
                f"the unit was {wword}. Cost line {cost_s} USD. Document is {sword}.")
    else:
        text = (f"Service sheet {n}: {eq} - {wword} - completed {date} - tech {tech} - "
                f"charges {cost_s}. Sign-off state: {sword}.")
    facts = {"equipment": eq, "work_type": work, "work_date": date,
             "technician": tech, "sign_off": sign}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    seed = a.seed
    seen = set()
    out = []
    n = 0
    while len(out) < a.per_task:
        text, facts = make_row(seed, n)
        key = " ".join(text.lower().split())
        if key not in seen:
            seen.add(key)
            out.append({"id": f"d-s{seed}-t1309-{len(out):02d}", "sample_no": 1309,
                        "input": text, "facts": facts})
        n += 1
    for row in out:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
