import argparse
import hashlib
import json
import sys

SITES = ["Harbor Supply Portal", "Cedar Ticketing Hub", "Maple Billing Site", "Northwind Member Area", "Atlas Booking Web"]
FEATURES = ["Order Tracking", "Invoice Download", "Account Login", "Search Results", "Checkout Page", "Profile Settings"]
NTYPES = {
    "problem": ["outage", "error", "is down", "failing"],
    "resolution": ["resolved", "restored", "fixed"],
    "change": ["release", "update", "deployed change", "new version"],
}
STATUS = ["investigating", "identified", "resolved", "scheduled", "deployed"]
ACTIONS = {
    "none": "no action needed",
    "re-login": "log in again",
    "clear cache": "clear your cache",
    "update bookmarks": "update bookmarks",
    "retry later": "try again later",
}
MESSAGES = {
    "problem": ["Order status pages are returning errors.", "Invoice files fail to download.", "Sign-in requests time out intermittently."],
    "resolution": ["The earlier fault has been corrected.", "Service on this page is back to normal."],
    "change": ["A new layout for this page is now live.", "Search filters were updated in this release."],
}


def h(s):
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


def pick(seq, key):
    return seq[h(key) % len(seq)]


def build(seed, n):
    key = f"{seed}-{n}"
    ntype = pick(list(NTYPES.keys()), key + "t")
    cue = pick(NTYPES[ntype], key + "c")
    status = pick(STATUS, key + "s")
    action = pick(list(ACTIONS.keys()), key + "a")
    site = pick(SITES, key + "site")
    feature = pick(FEATURES, key + "f")
    msg = pick(MESSAGES[ntype], key + "m")
    month = 1 + h(key + "mo") % 12
    day = 1 + h(key + "d") % 28
    year = 2025 + h(key + "y") % 2
    date = f"{year:04d}-{month:02d}-{day:02d}"
    style = h(key + "st") % 3
    if style == 0:
        text = (f"{site} incident record. Feature: {feature}. Event: {cue}. "
                f"Current status: {status}. Effective {date}. "
                f"User guidance: {ACTIONS[action]}. Summary: {msg}")
    elif style == 1:
        text = (f"Ticket log\n{feature} | {site} | {date}\n"
                f"Type of event: {cue}\nStatus: {status}\n"
                f"Recommended user step: {ACTIONS[action]}\nDetail: {msg}")
    else:
        text = (f"Packet of notes. First, the site {site} is affected in {feature}. "
                f"We recorded a {cue} with status {status}, effective {date}. "
                f"For users: {ACTIONS[action]}. {msg}")
    facts = {
        "site": site, "feature": feature, "notice_type": ntype, "status": status,
        "effective_date": date, "user_action": action, "message": msg,
    }
    return {"id": f"d-s{seed}-t297-{n:02d}", "sample_no": 297, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, n)) + "\n")


if __name__ == "__main__":
    main()
