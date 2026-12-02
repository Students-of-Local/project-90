import argparse
import hashlib
import json
import sys

FAMILY = "s0158"
SAMPLE_NO = 158
PER_TASK_DEFAULT = 10

STATUS_CUES = {
    "delivered": ["delivered", "signed for"],
    "in_transit": ["in transit", "departed", "en route"],
    "exception": ["exception", "damaged", "lost", "refused"],
}

SHIP_PREFIXES = ["SH", "SHP", "LG", "BX"]
THRESH_OPTIONS = [30, 60, 90, 180, 365]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_num(v, style):
    if style == 0 and v >= 1000:
        return f"{v:,}"
    return str(v)


def make_case(seed, n):
    thresh = pick(THRESH_OPTIONS, seed, n, "thresh")
    count = 2 + h(seed, n, "count") % 4
    statuses = ["delivered", "in_transit", "exception"]
    records = []
    for i in range(count):
        prefix = pick(SHIP_PREFIXES, seed, n, f"pre{i}")
        sid = f"{prefix}-{1000 + (h(seed, n, f'id{i}') % 8999)}"
        ev = statuses[(h(seed, n, f"ev{i}") + i) % 3]
        # include ages on both sides of and exactly at the threshold
        mode = h(seed, n, f"age{i}") % 4
        if mode == 0:
            age = thresh
        elif mode == 1:
            age = max(0, thresh - 1 - (h(seed, n, f"d{i}") % 20))
        elif mode == 2:
            age = thresh + 1 + (h(seed, n, f"e{i}") % 200)
        else:
            age = h(seed, n, f"f{i}") % (thresh + 100)
        records.append({"shipment_id": sid, "event": ev, "age_days": age})

    facts = {
        "policy": {"extended_retention_min_days": thresh},
        "records": records,
    }

    lines = [
        f"Corporate records policy: records whose age in days is at or above the minimum of {thresh} days move to extended retention."
    ]
    lines.append("Shipment log excerpt:")
    for i, r in enumerate(records):
        cue = pick(STATUS_CUES[r["event"]], seed, n, f"cue{i}")
        style = h(seed, n, f"style{i}") % 2
        age_txt = fmt_num(r["age_days"], style)
        if h(seed, n, f"abbr{i}") % 2 == 0:
            lines.append(f"- Shipment {r['shipment_id']}: logged {cue}, age {age_txt} days")
        else:
            lines.append(f"- {r['shipment_id']} | {cue} | {age_txt} days since logged")
    text = "\n".join(lines)

    inp = {"document": text, "task": "Maintain these logistics records according to the corporate records policy and return the updated record entries."}
    return inp, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, default=PER_TASK_DEFAULT)
    a = ap.parse_args()
    out = sys.stdout
    for n in range(a.per_task):
        inp, facts = make_case(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": inp,
            "facts": facts,
        }
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
