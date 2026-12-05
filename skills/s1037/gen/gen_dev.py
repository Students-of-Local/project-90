import argparse
import hashlib
import json
import sys


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


NAMES = [
    "Harbor Supply Co", "Delta Print Works", "Birch Lane Cafe", "Orion Freight",
    "Alder Tools", "Quartz Dental", "Pine Ridge Clinic", "Cobalt Media",
    "Mesa Grill", "Tidewater Labs", "Summit Forge", "Lantern Books",
    "Granite Outfitters", "Willow Bakery", "Falcon Electric", "Meadow Dairy",
]
DEPTS = ["Accounting", "Sales", "Operations"]
SORTS = [
    ("name_a_to_z", "alphabetically by name"),
    ("amount_high_to_low", "largest amount first"),
    ("record_no", "by record number"),
]


def money(x):
    return f"{x:.2f}"


def build(seed, n):
    k = h(seed, n)
    nm = 3 + (k % 4)
    names = [NAMES[(k + i * 7) % len(NAMES)] for i in range(nm)]
    names = list(dict.fromkeys(names))
    base = 100 + (k % 900)
    master = []
    for i, nme in enumerate(names):
        rn = f"R-{100 + ((k >> (i + 2)) % 900)}"
        d = DEPTS[(k + i) % 3]
        amt = round(base + i * 137.25 + ((k >> i) % 500) / 4, 2)
        master.append({"record_no": rn, "name": nme, "dept": d, "amount": amt})
    seen = set()
    uniq = []
    for r in master:
        if r["record_no"] not in seen:
            seen.add(r["record_no"])
            uniq.append(r)
    master = uniq
    updates = []
    for j, r in enumerate(master[: 1 + (k % 2)]):
        updates.append({"record_no": r["record_no"], "new_amount": round(r["amount"] + 50 + j * 10, 2)})
    merge = []
    for j in range(1 + (k % 3)):
        if j == 0 and master:
            src = master[0]
            merge.append({"record_no": src["record_no"], "name": src["name"], "dept": src["dept"], "amount": src["amount"]})
        else:
            merge.append({"record_no": f"R-{600 + (k + j * 13) % 300}",
                          "name": NAMES[(k + j * 5 + 3) % len(NAMES)],
                          "dept": DEPTS[(k + j) % 3],
                          "amount": round(200 + j * 75.5 + (k % 100), 2)})
    sort_order, sort_cue = SORTS[k % 3]
    dept = DEPTS[(k >> 3) % 3]
    facts = {"sort_order": sort_order, "retrieve_dept": dept, "master": master,
             "updates": updates, "merge_file": merge}
    lines = []
    lines.append(f"Please pull the {dept} records and give them {sort_cue}.")
    lines.append("MASTER LIST")
    for r in master:
        lines.append(f"{r['record_no']} | {r['name']} | {r['dept']} | ${money(r['amount'])}")
    lines.append("UPDATE MEMO")
    for u in updates:
        lines.append(f"Correct {u['record_no']} to ${money(u['new_amount'])}")
    lines.append("MERGE FILE")
    for r in merge:
        lines.append(f"{r['record_no']} | {r['name']} | {r['dept']} | ${money(r['amount'])}")
    text = "\n".join(lines)
    return {"id": f"d-s{seed}-t1037-{n:02d}", "sample_no": 1037, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, n)) + "\n")


if __name__ == "__main__":
    main()
