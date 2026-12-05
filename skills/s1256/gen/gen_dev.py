import argparse
import hashlib
import json
import datetime

OFFICES = [
    "Riverside Municipal Clerk",
    "Harbor County Clerk's Office",
    "Northfield License Bureau",
    "Maple Ridge Court Clerk",
    "Eastgate Municipal Records",
]
OWNERS = [
    "Ortega Records Unit",
    "Halvorsen Licensing",
    "Brandt Filing Desk",
    "Okafor Correspondence",
    "Lindqvist Court Services",
    "Mensah Permits Office",
]
STATUS_CUES = {
    "awaiting_reply": ["awaiting reply", "pending response", "open"],
    "reply_sent": ["reply sent", "responded", "answered"],
    "escalated": ["escalated", "referred to supervisor"],
}
CLOSED_CUES = {
    "yes": ["closed: yes", "closed"],
    "no": ["closed: no", "still open"],
}
PREFIXES = ["CR", "LT", "NT", "RQ"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def make_facts(seed, n):
    base = datetime.date(2026, 1, 5)
    as_of = base + datetime.timedelta(days=60 + h(seed, n, "asof") % 90)
    window = pick([7, 10, 14, 21, 30], seed, n, "win")
    count = 2 + h(seed, n, "cnt") % 4
    items = []
    prefix = pick(PREFIXES, seed, n, "pre")
    for i in range(count):
        days_ago = 3 + h(seed, n, f"d{i}") % 70
        recv = as_of - datetime.timedelta(days=days_ago)
        status = pick(list(STATUS_CUES), seed, n, f"s{i}")
        closed = "yes" if status == "reply_sent" and h(seed, n, f"c{i}") % 2 else "no"
        items.append({
            "ref": f"{prefix}-{400 + h(seed, n, f'r{i}') % 600:04d}",
            "received_date": recv.isoformat(),
            "owner": pick(OWNERS, seed, n, f"o{i}"),
            "status": status,
            "closed": closed,
        })
    return {
        "office": pick(OFFICES, seed, n, "office"),
        "as_of_date": as_of.isoformat(),
        "follow_up_window_days": window,
        "items": items,
    }


def status_phrase(seed, n, i, status):
    return pick(STATUS_CUES[status], seed, n, f"sp{i}")


def closed_phrase(seed, n, i, closed):
    return pick(CLOSED_CUES[closed], seed, n, f"cp{i}")


def render(seed, n, facts):
    layout = h(seed, n, "layout") % 3
    lines = []
    office = facts["office"]
    asof = facts["as_of_date"]
    win = facts["follow_up_window_days"]
    if layout == 0:
        lines.append(f"{office} correspondence tracking log")
        lines.append(f"As of {asof}. Follow-up window: {win} calendar days from receipt.")
        lines.append("Ref | Received | Owner | Status | Closed")
        for i, it in enumerate(facts["items"]):
            lines.append(
                f"{it['ref']} | {it['received_date']} | {it['owner']} | "
                f"{status_phrase(seed, n, i, it['status'])} | {closed_phrase(seed, n, i, it['closed'])}"
            )
    elif layout == 1:
        lines.append(f"Log kept by {office}. Status as of {asof}; the follow-up policy allows {win} days after each letter arrives.")
        for i, it in enumerate(facts["items"]):
            lines.append(
                f"Item {it['ref']}, received {it['received_date']}, assigned to {it['owner']}, "
                f"currently {status_phrase(seed, n, i, it['status'])}, {closed_phrase(seed, n, i, it['closed'])}."
            )
    else:
        lines.append(f"Packet from {office}.")
        lines.append(f"Cover note: tracking as of {asof}. Response window {win} days.")
        for i, it in enumerate(facts["items"]):
            lines.append(f"Entry {i + 1}: {it['ref']} arrived {it['received_date']}; owner {it['owner']}; "
                         f"{status_phrase(seed, n, i, it['status'])}; {closed_phrase(seed, n, i, it['closed'])}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    for n in range(args.per_task):
        facts = make_facts(seed, n)
        text = render(seed, n, facts)
        row = {
            "id": f"d-s{seed}-t1256-{n:02d}",
            "sample_no": 1256,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row))


if __name__ == "__main__":
    main()
