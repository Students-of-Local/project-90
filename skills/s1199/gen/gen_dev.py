import argparse
import hashlib
import json

FAMILY_SAMPLE = 1199
TASK_ID = "11328"

REQUEST_TYPES = ["address_change", "theft_or_loss", "special_service"]
SERVICE_LEVELS = ["registered", "priority", "none"]

NAMES = [
    "Maria Ostrowski", "Daniel Hwang", "Priya Raman", "Tomasz Kowalczyk",
    "Grace Mensah", "Liam Fitzgerald", "Aiko Tanaka", "Samuel Okafor",
    "Elena Petrova", "Omar Haddad", "Rebecca Lindqvist", "Yusuf Demir",
]

CUES = {
    "address_change": ["change of address", "forwarding", "new address"],
    "theft_or_loss": ["theft", "lost mail", "missing mail", "stolen"],
    "special_service": ["registered", "priority mail", "certified"],
}
LEVEL_CUES = {
    "registered": ["registered"],
    "priority": ["priority mail", "priority"],
    "none": ["no special service", "standard"],
}


def h(seed, n, salt):
    d = hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest()
    return int(d, 16)


def make_row(seed, n):
    k = h(seed, n, "all")
    rt = REQUEST_TYPES[k % 3]
    if rt == "special_service":
        lvl = ["registered", "priority"][(k >> 4) % 2]
    else:
        lvl = SERVICE_LEVELS[(k >> 4) % 3]
    name = NAMES[(k >> 8) % len(NAMES)]
    month = 1 + (k >> 12) % 12
    day = 1 + (k >> 16) % 28
    year = 2025 + (k >> 20) % 2
    date = f"{year:04d}-{month:02d}-{day:02d}"
    tn_digits = "".join(str((h(seed, n, f"t{i}") % 10)) for i in range(13))
    tracking = f"RR {tn_digits[:4]} {tn_digits[4:9]} {tn_digits[9:]} US"
    if rt == "address_change" and (k >> 24) % 2 == 0:
        tracking = "NONE"
    if rt == "address_change":
        lvl = "none"

    cue_rt = CUES[rt][(k >> 28) % len(CUES[rt])]
    cue_lvl = LEVEL_CUES[lvl][(k >> 30) % len(LEVEL_CUES[lvl])]

    style = (k >> 34) % 3
    if style == 0:
        text = (f"{name} | request: {cue_rt} | effective {date} | "
                f"service: {cue_lvl} | tracking {tracking}")
    elif style == 1:
        text = (f"Customer record. Name: {name}. This is a {cue_rt} request, "
                f"effective {date}, with {cue_lvl} handling. Tracking number: {tracking}.")
    else:
        text = (f"Packet: [1] clerk note for {name}; {cue_rt}. "
                f"[2] dates: effective {date}. [3] service {cue_lvl}; tracking {tracking}.")

    facts = {
        "request_type": rt,
        "customer_name": name,
        "effective_date": date,
        "service_level": lvl,
        "tracking_number": tracking,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    idx = 0
    n = 0
    while n < args.per_task:
        text, facts = make_row(args.seed, idx)
        idx += 1
        key = " ".join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            "id": f"d-s{args.seed}-t{TASK_ID}-{n:02d}",
            "sample_no": FAMILY_SAMPLE,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))
        n += 1


if __name__ == "__main__":
    main()
