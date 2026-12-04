import argparse
import hashlib
import json
import sys

FAMILY = "s0158"
STATEMENT = "Maintain logistics records in accordance with corporate policies."
TASK_NO = 158

POLICY_IDS = ["Policy LG-204", "Policy LG-311", "Policy LG-118", "Policy LG-407"]
SHIP_PREFIX = ["SH", "SHP", "BL", "CN"]
REQ_FIELD_COUNTS = [3, 4, 5, 6]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def make_row(seed, n):
    policy_id = POLICY_IDS[h(seed, n, "p") % len(POLICY_IDS)]
    required = REQ_FIELD_COUNTS[h(seed, n, "r") % len(REQ_FIELD_COUNTS)]
    count = 2 + h(seed, n, "c") % 4
    prefix = SHIP_PREFIX[h(seed, n, "s") % len(SHIP_PREFIX)]
    base = 1000 + h(seed, n, "b") % 8000
    records = []
    for i in range(count):
        sid = f"{prefix}-{base + i}"
        present = h(seed, n, f"f{i}") % (required + 1)
        records.append({"shipment_id": sid, "fields_present": present})
    facts = {
        "policy": {"policy_id": policy_id, "required_fields": required},
        "records": records,
    }
    lines = []
    style = h(seed, n, "style") % 3
    lines.append(f"Logistics record packet. {policy_id} requires {required} fields on every shipment record.")
    if style == 0:
        lines.append("Shipment | Fields filled")
        for r in records:
            lines.append(f"{r['shipment_id']} | {r['fields_present']} of {required} filled")
    elif style == 1:
        for r in records:
            lines.append(f"Shipment {r['shipment_id']} has {r['fields_present']} of the {required} required entries completed.")
    else:
        lines.append("Packet items:")
        for r in records:
            lines.append(f"- {r['shipment_id']}: {r['fields_present']} required fields present (requirement {required}).")
    text = "\n".join(lines)
    return {"id": f"d-s{seed}-t{TASK_NO}-{n:02d}", "sample_no": TASK_NO, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        sys.stdout.write(json.dumps(make_row(args.seed, n)) + "\n")


if __name__ == "__main__":
    main()
