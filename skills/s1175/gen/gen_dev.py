import argparse
import hashlib
import json
import sys

FAMILY = "s1175"
TASK_ID = "9754"
SAMPLE_NO = 1175
CABINS = ["economy", "business", "first"]
CABIN_CUES = {"economy": ["Economy", "Coach"], "business": ["Business"], "first": ["First"]}
STATUS_CUES = {"open": ["OPEN"], "stop_sale": ["STOP SALE"]}
NAMES = ["Harbor Supply Co", "Dana Pike", "Ivo Reyes", "Lena Ortiz", "Omar Vale",
         "Pat Lowe", "Tamsin Ruiz", "Brook Valley Tours", "Kai Moreno", "Mira Holt",
         "Sol Bennett", "Ada Quill", "Nico Brandt", "Frida Osei", "Yusuf Dale"]
SERVICES = ["Coastal Express 214", "Northline Sailing 8", "Prairie Rail 37", "Summit Tour 12"]


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def fmt_num(n, key):
    if n >= 1000 and h(key + "c") % 2 == 0:
        return f"{n:,}"
    return str(n)


def build(seed, n):
    key = f"{seed}-{n}"
    service = pick(SERVICES, key + "s")
    ndates = 2 + h(key + "nd") % 2
    base_day = 1 + h(key + "d") % 20
    dates = [f"2026-05-{base_day + i:02d}" for i in range(ndates)]
    inventory = []
    for di, d in enumerate(dates):
        cabins = CABINS[:2 + (h(key + f"cn{di}") % 2)]
        for ci, cab in enumerate(cabins):
            cap = 4 + h(key + f"cap{di}{ci}") % 40
            booked = h(key + f"bk{di}{ci}") % (cap + 1)
            status = "stop_sale" if h(key + f"st{di}{ci}") % 5 == 0 else "open"
            inventory.append({"date": d, "cabin": cab, "capacity": cap,
                              "booked": booked, "status": status})
    requests = []
    nreq = 4 + h(key + "nr") % 3
    for ri in range(nreq):
        r = {"customer": pick(NAMES, key + f"cu{ri}"),
             "date": pick(dates + ["2026-06-01"], key + f"rd{ri}"),
             "cabin": pick(CABINS, key + f"rc{ri}"),
             "party_size": 1 + h(key + f"ps{ri}") % 5}
        requests.append(r)
    facts = {"service_name": service, "inventory": inventory, "requests": requests}
    layout = h(key + "lay") % 3
    lines = []
    if layout == 0:
        lines.append(f"Inventory chart: {service}")
        lines.append("Date | Cabin | Capacity | Booked | Status")
        for row in inventory:
            cab_word = pick(CABIN_CUES[row["cabin"]], key + row["date"] + row["cabin"])
            st_word = STATUS_CUES[row["status"]][0]
            lines.append(f"{row['date']} | {cab_word} | {fmt_num(row['capacity'], key + 'c' + row['date'])} | {row['booked']} | {st_word}")
        lines.append("")
        lines.append("Requests in order:")
        for i, r in enumerate(requests, 1):
            cab_word = pick(CABIN_CUES[r["cabin"]], key + f"rw{i}")
            lines.append(f"{i}. {r['customer']} wants {r['date']} {cab_word} for {r['party_size']}")
    elif layout == 1:
        lines.append(f"Service {service}. Seat chart follows.")
        for row in inventory:
            cab_word = pick(CABIN_CUES[row["cabin"]], key + row["date"] + "p" + row["cabin"])
            st_word = STATUS_CUES[row["status"]][0]
            lines.append(f"On {row['date']} the {cab_word} cabin holds {fmt_num(row['capacity'], key + 'p' + row['date'])} seats, {row['booked']} already booked, status {st_word}.")
        lines.append("Customer requests, in the order received:")
        for r in requests:
            cab_word = pick(CABIN_CUES[r["cabin"]], key + r["customer"] + "pp")
            lines.append(f"{r['customer']} asks for {r['party_size']} space(s) in {cab_word} on {r['date']}.")
    else:
        lines.append(f"Packet for {service}")
        lines.append("Document A - inventory extract")
        for row in inventory:
            cab_word = pick(CABIN_CUES[row["cabin"]], key + row["date"] + "q" + row["cabin"])
            st_word = STATUS_CUES[row["status"]][0]
            lines.append(f"{row['date']}, {cab_word}: capacity {fmt_num(row['capacity'], key + 'q' + row['date'])}; booked {row['booked']}; {st_word}")
        lines.append("Document B - booking requests")
        for r in requests:
            cab_word = pick(CABIN_CUES[r["cabin"]], key + r["customer"] + "qq")
            lines.append(f"Request from {r['customer']}: date {r['date']}, cabin {cab_word}, party {r['party_size']}")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {"id": f"d-s{a.seed}-t{TASK_ID}-{n:02d}", "sample_no": SAMPLE_NO,
               "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
