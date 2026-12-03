import argparse
import hashlib
import json
import sys

FAMILY = "s1335"
TASK_SAMPLE = 1335

SITES = [
    "Harbor Supply Co", "Riverside Hall", "Oak Street Chapel", "Northgate Studio B",
    "Cedar Point Lobby", "Lakeview Auditorium", "Summit Meeting Room 4", "Brookfield Library",
]
EQUIP = [
    ("Projector", "PJ"), ("Display", "DS"), ("Amplifier", "AM"), ("Mixer", "MX"),
    ("Speaker Array", "SA"), ("Video Switcher", "VS"),
]
PARAMS = [
    ("Audio level", "dB"), ("Lamp hours", "h"), ("Brightness", "nits"),
    ("Signal latency", "ms"), ("Input voltage", "V"), ("Frame rate", "fps"),
]
MAINT = [
    "Cleaned air filter", "Replaced lamp cooling fan", "Recalibrated color profile",
    "Tightened rack mounts", "Updated firmware", "Replaced HDMI cable",
]
SERVICE_CUES = {
    "installation": ["installed", "installation"],
    "repair": ["repaired", "repair"],
    "maintenance": ["serviced", "maintenance"],
    "test": ["tested", "test only"],
}
RESULT_CUES = {"pass": ["passed", "pass"], "fail": ["failed", "fail"]}


def h(seed, n, k):
    return int(hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest(), 16)


def fmt_num(v, comma):
    if comma and abs(v) >= 1000 and float(v).is_integer():
        return f"{int(v):,}"
    return str(v)


def build(seed, n):
    sel = lambda k, m: h(seed, n, k) % m
    site = SITES[sel(1, len(SITES))]
    ename, eprefix = EQUIP[sel(2, len(EQUIP))]
    wo = f"WO-{40000 + h(seed, n, 3) % 9000}"
    equip = f"{ename} {eprefix}-{100 + h(seed, n, 4) % 900}"
    stype = list(SERVICE_CUES)[sel(5, 4)]
    result = ["pass", "fail"][sel(6, 2)]
    nread = 1 + sel(7, 3)
    readings = []
    for i in range(nread):
        pname, unit = PARAMS[(sel(8 + i, len(PARAMS)))]
        if unit == "dB" or unit == "V" or unit == "ms":
            val = round(10 + (h(seed, n, 20 + i) % 9000) / 100, 1)
        else:
            val = 50 + h(seed, n, 20 + i) % 4000
        readings.append({"parameter": pname, "value": val, "unit": unit})
    nmaint = sel(15, 3) + 1
    maint = [MAINT[(sel(16 + i, len(MAINT)))] for i in range(nmaint)]
    comma = sel(30, 2) == 0
    style = sel(31, 3)
    sc = SERVICE_CUES[stype][sel(32, 2)]
    rc = RESULT_CUES[result][sel(33, 2)]

    rlines = []
    for r in readings:
        rlines.append(f"{r['parameter']}: {fmt_num(r['value'], comma)} {r['unit']}")
    if style == 0:
        body = (f"Work order {wo} at {site}. Equipment {equip} was {sc} today. "
                f"Overall the unit {rc} testing. Readings: " + "; ".join(rlines) + ". "
                "Maintenance performed: " + "; ".join(maint) + ".")
        inp = body
    elif style == 1:
        inp = (f"WORK ORDER REGISTER\nRef | Site | Item | Action | Outcome\n"
               f"{wo} | {site} | {equip} | {sc} | {rc}\n"
               "TEST READINGS\n" + "\n".join(rlines) + "\n"
               "MAINTENANCE LOG\n" + "\n".join(f"- {m}" for m in maint))
    else:
        inp = (f"Packet note 1: {site} call logged as {wo}.\n"
               f"Packet note 2: technician records the {equip}, {sc}, result {rc}.\n"
               f"Packet note 3: test values {'; '.join(rlines)}.\n"
               f"Packet note 4: work done {'; '.join(maint)}.")

    facts = {
        "work_order_id": wo,
        "site": site,
        "equipment": equip,
        "service_type": stype,
        "test_result": result,
        "readings": readings,
        "maintenance_items": maint,
    }
    return inp, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        inp, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{TASK_SAMPLE}-{n:02d}",
            "sample_no": TASK_SAMPLE,
            "input": inp,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
