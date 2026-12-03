#!/usr/bin/env python3
# Development case generator for family s1175.
import argparse
import hashlib
import json

FAMILY = "s1175"
SAMPLE_NOS = [1175]

CUST = ["Harbor Supply Co", "Dana Okoye", "Lee Park", "Mira Tanaka", "Northgate Labs",
        "Oscar Velez", "Priya Nair", "Blue Fern LLC", "Sam Whitfield", "Ruth Adeyemi"]
CLS = {"standard": ["standard", "coach"], "premium": ["premium", "first class"]}
STAT = {"open": ["open", "available"], "booked": ["booked", "sold"], "blocked": ["blocked", "out of service"]}


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def make_case(seed, n):
    key = f"{seed}-{n}"
    dates = ["2026-06-%02d" % (2 + (h(key + "d") % 5)), "2026-07-%02d" % (1 + (h(key + "e") % 9))]
    spaces = []
    k = 0
    for di, d in enumerate(dates):
        for j in range(3 + (h(f"{key}-sp{di}") % 3)):
            k += 1
            cls = "premium" if (h(f"{key}-c{k}") % 4 == 0) else "standard"
            st = ["open", "open", "booked", "blocked"][h(f"{key}-s{k}") % 4]
            spaces.append({"space_id": f"C{di+1}-{j+1}{'AB'[k%2]}", "travel_date": d,
                           "space_class": cls, "status": st})
    reqs = []
    for r in range(2 + (h(key + "r") % 3)):
        reqs.append({"customer": pick(CUST, f"{key}-n{r}"),
                     "travel_date": dates[h(f"{key}-rd{r}") % 2],
                     "space_class": "premium" if h(f"{key}-rc{r}") % 3 == 0 else "standard",
                     "party_size": 1 + (h(f"{key}-p{r}") % 3)})
    facts = {"spaces": spaces, "requests": reqs}

    lines = ["Seat availability chart:"]
    for i, s in enumerate(spaces):
        cw = CLS[s["space_class"]][h(f"{key}-cw{i}") % 2]
        sw = STAT[s["status"]][h(f"{key}-sw{i}") % 2]
        if i % 2 == 0:
            lines.append(f"{s['space_id']} on {s['travel_date']}, {cw}, {sw}")
        else:
            lines.append(f"- {s['travel_date']} | {s['space_id']} | {cw} | {sw}")
    lines.append("Customer queue:")
    for i, r in enumerate(reqs):
        cw = CLS[r["space_class"]][h(f"{key}-rw{i}") % 2]
        lines.append(f"{i+1}. {r['customer']} wants {r['party_size']} {cw} space(s) on {r['travel_date']}")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for sn in SAMPLE_NOS:
        for n in range(a.per_task):
            text, facts = make_case(a.seed, n)
            row = {"id": f"d-s{a.seed}-t{sn}-{n:02d}", "sample_no": sn,
                   "input": text, "facts": facts}
            print(json.dumps(row))


if __name__ == "__main__":
    main()
