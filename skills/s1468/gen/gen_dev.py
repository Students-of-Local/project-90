import argparse
import hashlib
import json
from datetime import date, timedelta

FIRST = ["Alvin", "Marta", "Dennis", "Priya", "Tomas", "Lena", "Rudy", "Colette", "Hamid", "Josie",
         "Orrin", "Nadia", "Gus", "Bianca", "Walt", "Imani", "Cyrus", "Odile", "Ramon", "Tess"]
LAST = ["Corrow", "Valdane", "Pruitt", "Okafor", "Brandt", "Hollis", "Mercado", "Tilden", "Vasko",
        "Lindqvist", "Ferrow", "Abara", "Kessler", "Doyle", "Naranjo", "Whitlow", "Sandoval", "Quigg",
        "Penhale", "Rourke"]
VEH = ["Unit {}", "Truck {}", "Tractor T-{}", "Rig {}", "Unit {}"]
PLACES = ["Fairview", "Ridgemont", "Oakhaven", "Larkspur", "Eastport", "Millbrook", "Cedar Falls",
          "Stonebridge", "Pinecrest", "Harlow"]
NOTES = ["{a} to {b} run", "dock wait at {a}", "drop and hook {a}", "local delivery {a}", "pre-trip, load at {a}",
         "backhaul {b} to {a}", "fuel stop, {b} run"]
CUES = {
    "current": ["up to date", "current"],
    "due": ["due soon", "due"],
    "overdue": ["overdue", "past due"],
}
STAT = ["current", "due", "overdue"]
TOTAL_LBL = ["Total on-duty hours", "Total hrs on duty", "On-duty total (hrs)", "Total ON-duty hrs"]
SERV_LBL = ["Last service", "Last PM", "Last serviced", "Most recent service"]
STAT_TPL = ["Service status: {c}", "PM status is {c}", "Maintenance is {c}", "Status: {c}"]


def H(seed, n, k):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest()
    return int(d[:12], 16)


def fmt(x):
    if float(x) == int(x):
        return str(int(x))
    return str(x)


def split_hours(seed, n, hours):
    U = int(round(hours * 2))
    off = 1 if U >= 100 else 2
    zero = set()
    z0 = H(seed, n, 20) % 7
    zero.add(z0)
    if off == 2:
        zero.add((z0 + 1 + H(seed, n, 21) % 5) % 7)
    w = [0 if i in zero else 3 + H(seed, n, 30 + i) % 4 for i in range(7)]
    s = sum(w)
    u = [U * x // s for x in w]
    rem = U - sum(u)
    i = H(seed, n, 22) % 7
    while rem > 0:
        if w[i % 7] > 0:
            u[i % 7] += 1
            rem -= 1
        i += 1
    return [x / 2 for x in u]


def odo(seed, n):
    v = 150000 + H(seed, n, 40) % 700000
    if H(seed, n, 41) % 2:
        return f"{v:,}"
    return str(v)


def make(seed, n):
    k = lambda j: H(seed, n, j)
    driver = FIRST[k(1) % 20] + " " + LAST[(k(2) // 3) % 20]
    num = 3 + k(3) % 480
    vehicle = VEH[k(4) % 5].format(num)
    start = date(2026, 1, 5) + timedelta(days=7 * (k(5) % 40))
    end = start + timedelta(days=6)
    if k(6) % 2:
        period = f"Week of {start.strftime('%B')} {start.day}"
    else:
        period = f"Week ending {end.strftime('%B')} {end.day}"
    if n % 4 == 0:
        hours = [60, 59.5, 60.5, 60, 61, 70][(n // 4 + seed) % 6]
    else:
        hours = (k(7) % 80 + 70) / 2
    if float(hours) == int(hours):
        hours = int(hours)
    status = STAT[(n + n // 3 + seed) % 3]
    rng = {"current": (8, 60), "due": (72, 88), "overdue": (96, 190)}[status]
    delta = rng[0] + k(8) % (rng[1] - rng[0] + 1)
    last = start - timedelta(days=delta)
    prior = last - timedelta(days=85 + k(9) % 16)
    last_s, prior_s = last.isoformat(), prior.isoformat()
    cue = CUES[status][k(10) % 2]
    stat_line = STAT_TPL[k(11) % 4].format(c=cue)
    tl = TOTAL_LBL[k(12) % 4]
    sl = SERV_LBL[k(13) % 4]
    od = odo(seed, n)
    daily = split_hours(seed, n, hours)
    days = [start + timedelta(days=i) for i in range(7)]
    places = [(PLACES[k(50 + i) % 10], PLACES[(k(60 + i) % 9 + 1 + k(50 + i)) % 10]) for i in range(7)]
    notes = [NOTES[k(70 + i) % len(NOTES)].format(a=places[i][0], b=places[i][1]) for i in range(7)]
    T = fmt(hours)
    lim = "Rule: maximum 60 hours on duty in 7 consecutive days (49 CFR 395.3); state intrastate limits no looser."
    layout = (n + seed) % 3
    lines = []
    if layout == 0:
        lines.append("DRIVER DUTY LOG AND EQUIPMENT RECORD")
        lines.append(f"Driver: {driver} | Vehicle: {vehicle} | Odometer: {od} mi")
        lines.append(f"Log period: {period}")
        lines.append("Date       | Day | On-duty hrs | Remarks")
        for i in range(7):
            h = daily[i]
            rem = "off duty, home terminal" if h == 0 else notes[i]
            lines.append(f"{days[i].isoformat()} | {days[i].strftime('%a')} | {fmt(h)} | {rem}")
        lines.append(f"{tl}: {T}")
        lines.append(lim)
        lines.append("Equipment record")
        lines.append(f"{sl}: {last_s}; earlier PM {prior_s}")
        lines.append(stat_line)
    elif layout == 1:
        parts = []
        if k(14) % 2:
            parts.append(f"{driver} drove {vehicle} for the log period '{period}', starting the week with {od} miles on the odometer.")
        else:
            parts.append(f"For the log period '{period}', the dispatcher's notes show that {driver} ran {vehicle}, which had {od} miles on the odometer.")
        run = ", ".join(f"{days[i].strftime('%a')} {fmt(daily[i])}" for i in range(7) if daily[i] > 0)
        parts.append(f"Daily on-duty hours were {run}; the {tl.lower()} came to {T}.")
        parts.append(lim)
        parts.append(f"The shop file lists the {sl.lower()} as {last_s} (the one before that was {prior_s}). {stat_line}.")
        lines.append(" ".join(parts))
    else:
        wo = 4000 + k(15) % 5000
        lines.append("--- ELD daily summary ---")
        lines.append(f"Driver {driver}, {vehicle}, {period}")
        for i in range(7):
            if daily[i] > 0:
                lines.append(f"{days[i].strftime('%a %m/%d')}: {fmt(daily[i])} hrs on duty ({notes[i]})")
            else:
                lines.append(f"{days[i].strftime('%a %m/%d')}: no duty")
        lines.append(f"{tl}: {T}")
        lines.append("")
        lines.append(f"--- Maintenance work order WO-{wo} ---")
        lines.append(f"Equipment: {vehicle}; odometer {od} mi")
        lines.append(f"{sl}: {last_s} (oil, filters, brake check). Previous PM {prior_s}.")
        lines.append(stat_line)
        lines.append("")
        lines.append("--- Compliance memo ---")
        lines.append(lim)
    text = "\n".join(lines)
    facts = {
        "driver": driver,
        "vehicle": vehicle,
        "period": period,
        "duty_hours": hours,
        "service": {"status": status, "last_service_date": last_s},
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = make(a.seed, n)
        key = " ".join(text.lower().split())
        extra = 0
        while key in seen:
            extra += 1
            text2, facts = make(a.seed + 1000 * extra, n)
            text = text2
            key = " ".join(text.lower().split())
        seen.add(key)
        print(json.dumps({"id": f"d-s{a.seed}-t1468-{n:02d}", "sample_no": 1468,
                          "input": text, "facts": facts}))


main()
