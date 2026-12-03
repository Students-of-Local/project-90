import argparse
import hashlib
import json
import sys

SITES = [
    "Harbor Supply Co portal",
    "Northvale Credit Union site",
    "Brightwater Learning Hub",
    "Cedar Ridge Transit app",
    "Ember Health Patient Portal",
    "Lumen Ticketing Website",
    "Pinecrest Municipal Services",
    "Quarry Street Shop",
]
AREAS = [
    "checkout page",
    "login form",
    "search results",
    "account settings",
    "booking calendar",
    "payment screen",
    "help center",
    "mobile menu",
]
KINDS = {
    "problem": ["outage", "problem", "error", "not loading", "issue"],
    "resolution": ["resolved", "fixed", "restored"],
    "change": ["change", "changed", "new", "removed"],
    "update": ["update", "updated", "release", "version"],
}
STATUS_CUES = {
    "ongoing": ["ongoing", "investigating", "still"],
    "resolved": ["resolved", "fixed", "restored"],
    "scheduled": ["scheduled", "planned", "will be"],
}
MESSAGES = {
    "problem": "Problem reported; investigating.",
    "resolution": "Problem resolved.",
    "change": "Change applied.",
    "update": "Update released.",
}
TASK_ID = "14752"


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def make_row(seed, n, idx):
    kind = pick(list(KINDS.keys()), seed, n, "kind")
    status = pick(list(STATUS_CUES.keys()), seed, n, "status")
    site = pick(SITES, seed, n, "site")
    area = pick(AREAS, seed, n, "area")
    month = 1 + h(seed, n, "month") % 12
    day = 1 + h(seed, n, "day") % 28
    year = 2025 + h(seed, n, "year") % 2
    date = f"{year:04d}-{month:02d}-{day:02d}"
    kind_cue = pick(KINDS[kind], seed, n, "kcue")
    status_cue = pick(STATUS_CUES[status], seed, n, "scue")
    style = h(seed, n, "style") % 3
    if style == 0:
        text = (f"{site} ticket log: {kind_cue} reported on the {area} on {date}. "
                f"Current state: {status_cue}. Please notify users.")
    elif style == 1:
        text = (f"Request: post a notice for {site}. Entry dated {date} concerns the "
                f"{area}; the item is a {kind_cue} and its status is {status_cue}.")
    else:
        text = (f"Notice request for the {area} in {site}: {kind_cue}, event date {date}, "
                f"status {status_cue}.")
    facts = {
        "site": site,
        "notice_kind": kind,
        "affected_area": area,
        "event_date": date,
        "status": status,
    }
    return {
        "id": f"d-s{seed}-t{TASK_ID}-{n:02d}",
        "sample_no": 297,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    out = sys.stdout
    for n in range(args.per_task):
        row = make_row(args.seed, n, 0)
        out.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
