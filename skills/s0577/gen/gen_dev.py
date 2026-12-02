import argparse
import hashlib
import json

STATIONS = ["HX-114", "RV-207", "CK-033", "LB-590", "MW-812", "NS-046"]
PARAMS = {
    "stage": ("ft", ["stage", "gage height"]),
    "discharge": ("cfs", ["discharge", "flow"]),
    "precipitation": ("in", ["precipitation", "rainfall"]),
    "water_temperature": ("degC", ["water temperature", "temp"]),
}
UNIT_CUES = {"ft": ["ft", "feet"], "cfs": ["cfs"], "in": ["in", "inches"], "degC": ["degC", "celsius"]}
RECIP = {
    "contractor": ["contractor"],
    "government": ["government", "agency"],
    "public": ["member of the public", "public"],
}
PARAM_ORDER = ["stage", "discharge", "precipitation", "water_temperature"]
RECIP_ORDER = ["contractor", "government", "public"]

STATEMENT = ("Locate and deliver information or data as requested by customers, such as "
             "contractors, government entities, and members of the public.")


def h(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(seq, seed, n, tag):
    return seq[h(seed, n, tag) % len(seq)]


def make_row(seed, n):
    param = pick(PARAM_ORDER, seed, n, "param")
    unit, pcues = PARAMS[param]
    recip = pick(RECIP_ORDER, seed, n, "recip")
    station = pick(STATIONS, seed, n, "station")
    month = 1 + h(seed, n, "month") % 12
    day0 = 1 + h(seed, n, "day0") % 20
    count = 3 + h(seed, n, "count") % 5
    base = 1 + (h(seed, n, "base") % 900) / 10.0
    readings = []
    for i in range(count):
        v = base + ((h(seed, n, f"r{i}") % 200) - 100) / 50.0
        readings.append(round(v, 2))
    d0 = f"2026-{month:02d}-{day0:02d}"
    d1 = f"2026-{month:02d}-{day0 + count - 1:02d}"
    pcue = pcues[h(seed, n, "pcue") % len(pcues)]
    ucue = UNIT_CUES[unit][h(seed, n, "ucue") % len(UNIT_CUES[unit])]
    rcue = RECIP[recip][h(seed, n, "rcue") % len(RECIP[recip])]
    vals = ", ".join(f"{x:.2f}" for x in readings)
    style = h(seed, n, "style") % 3
    if style == 0:
        text = (f"Data request from {rcue} for station {station}. Requested parameter: {pcue}, "
                f"unit {ucue}. Period {d0} through {d1}. Logged readings: {vals}.")
    elif style == 1:
        text = (f"Log entry {station} | {pcue} ({ucue}) | {d0} to {d1} | "
                f"readings {vals} | requester category: {rcue}")
    else:
        text = (f"Customer note: a {rcue} asked for {pcue} data at {station} in {ucue} "
                f"from {d0} to {d1}. Readings on file: {vals}.")
    facts = {
        "station_id": station,
        "parameter": param,
        "unit": unit,
        "period_start": d0,
        "period_end": d1,
        "readings": readings,
        "recipient_category": recip,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        text, facts = make_row(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t577-{n:02d}",
            "sample_no": 577,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
