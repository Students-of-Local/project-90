import argparse
import hashlib
import json
import math

FAMILY_SAMPLE = 498
TASK_ID = "22126"

STATIONS = ["Alder Knoll", "Cedar Ridge", "Birch Hollow", "Maple Flat", "Oak Terrace", "Pine Bluff", "Willow Gap", "Spruce Point"]


def h(seed, n, salt):
    return hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()


def rnd(seed, n, salt, lo, hi):
    b = h(seed, n, salt)
    v = int.from_bytes(b[:8], "big") / 2**64
    return lo + (hi - lo) * v


def pick(seed, n, salt, options):
    b = h(seed, n, salt)
    return options[int.from_bytes(b[:4], "big") % len(options)]


def fmt(x, nd=1):
    return f"{x:.{nd}f}"


def make_row(seed, n):
    station = pick(seed, n, "st", STATIONS)
    dist = round(rnd(seed, n, "dist", 300, 3000), 1)
    temp = round(rnd(seed, n, "temp", -5, 35), 1)
    pres = round(rnd(seed, n, "pres", 950, 1030), 1)
    hum = round(rnd(seed, n, "hum", 10, 95), 1)
    nlegs = 2 + int.from_bytes(h(seed, n, "nl")[:2], "big") % 3
    legs = []
    for i in range(nlegs):
        legs.append({
            "length_m": round(rnd(seed, n, f"L{i}", 80, 600), 1),
            "bearing_deg": round(rnd(seed, n, f"B{i}", 0, 359), 1),
        })
    closing = round(rnd(seed, n, "cb", 0, 359), 1)
    start_elev = round(rnd(seed, n, "se", 50, 400), 2)
    bs = round(rnd(seed, n, "bs", 0.5, 2.5), 2)
    fs = round(rnd(seed, n, "fs", 0.3, 2.5), 2)
    facts = {
        "station": station,
        "sight_distance_m": dist,
        "temperature_c": temp,
        "pressure_hpa": pres,
        "traverse_legs": legs,
        "closing_bearing_deg": closing,
        "start_elevation_m": start_elev,
        "backsight_m": bs,
        "foresight_m": fs,
        "humidity_pct": hum,
    }
    leg_txt = "; ".join(
        f"leg {i+1} length {fmt(l['length_m'])} m bearing {fmt(l['bearing_deg'])} deg"
        for i, l in enumerate(legs)
    )
    style = int.from_bytes(h(seed, n, "sty")[:2], "big") % 3
    if style == 0:
        text = (
            f"FIELD NOTES - station {station}\n"
            f"Sight distance (horiz) {fmt(dist)} m. Air temp {fmt(temp)} C. "
            f"Station pressure {fmt(pres)} hPa. Rel. humidity {fmt(hum)}%.\n"
            f"Traverse: {leg_txt}\n"
            f"Closing line bearing {fmt(closing)} deg.\n"
            f"Level run: start BM elev {fmt(start_elev, 2)} m; BS {fmt(bs, 2)} m; FS {fmt(fs, 2)} m."
        )
    elif style == 1:
        rows = ["| leg | length_m | bearing_deg |", "|---|---|---|"]
        for i, l in enumerate(legs):
            rows.append(f"| {i+1} | {fmt(l['length_m'])} | {fmt(l['bearing_deg'])} |")
        text = (
            f"Survey book, occupied {station}\n"
            f"sight distance: {fmt(dist)} m | air temp: {fmt(temp)} C | pressure: {fmt(pres)} hPa | humidity {fmt(hum)} percent\n"
            + "\n".join(rows) + "\n"
            f"closing bearing {fmt(closing)} degrees\n"
            f"levels: start elevation {fmt(start_elev, 2)} metres, backsight {fmt(bs, 2)}, foresight {fmt(fs, 2)}"
        )
    else:
        text = (
            f"Crew log -- {station}. Dist {fmt(dist)}m, T {fmt(temp)}C, P {fmt(pres)}hPa, RH {fmt(hum)}%.\n"
            f"Legs: {leg_txt}. Close brg {fmt(closing)}.\n"
            f"Benchmark {fmt(start_elev, 2)} m; rod BS {fmt(bs, 2)} / FS {fmt(fs, 2)}."
        )
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = make_row(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{FAMILY_SAMPLE}-{n:02d}",
            "sample_no": FAMILY_SAMPLE,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
