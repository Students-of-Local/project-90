import argparse
import hashlib
import json
import sys
import datetime

FAMILY = "s1256"
SAMPLE_NO = 1256
TASK_ID = "23287"

REFS = ["CL-2041", "CL-2042", "CL-2057", "CL-2063", "CL-2078", "CL-2091", "CL-2104", "CL-2118", "CL-2126", "CL-2139", "CL-2145", "CL-2152"]

OPEN_CUES = ["open", "pending", "awaiting reply"]
CLOSED_CUES = ["closed", "resolved", "done"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt=""):
    return seq[h(seed, n, salt) % len(seq)]


def date_str(base, offset):
    d = base + datetime.timedelta(days=offset)
    return d.isoformat()


def build(seed, n):
    base = datetime.date(2026, 1, 1) + datetime.timedelta(days=h(seed, n, "base") % 120)
    as_of = base + datetime.timedelta(days=30 + h(seed, n, "asof") % 30)
    count = 2 + h(seed, n, "count") % 4
    refs_pool = list(REFS)
    items = []
    for i in range(count):
        ref = refs_pool.pop(h(seed, n, f"ref{i}") % len(refs_pool))
        status = "open" if h(seed, n, f"st{i}") % 2 == 0 else "closed"
        due_off = (as_of - base).days - 15 + h(seed, n, f"due{i}") % 30
        nxt_off = (as_of - base).days - 10 + h(seed, n, f"nx{i}") % 25
        items.append({
            "ref": ref,
            "status": status,
            "due_date": date_str(base, due_off),
            "next_action_date": date_str(base, nxt_off),
        })
    facts = {"as_of": as_of.isoformat(), "items": items}

    lines = []
    style = h(seed, n, "style") % 3
    as_of_label = pick(["Reporting date", "As of", "Log date"], seed, n, "asofl")
    if style == 0:
        lines.append(f"Correspondence follow-up register. {as_of_label}: {facts['as_of']}.")
        lines.append("Ref | Status | Follow-up due | Next action")
        for it in items:
            cue = pick(OPEN_CUES if it["status"] == "open" else CLOSED_CUES, seed, n, it["ref"])
            lines.append(f"{it['ref']} | {cue} | {it['due_date']} | {it['next_action_date']}")
    elif style == 1:
        lines.append(f"Office tracking log. {as_of_label} is {facts['as_of']}.")
        for it in items:
            cue = pick(OPEN_CUES if it["status"] == "open" else CLOSED_CUES, seed, n, it["ref"] + "p")
            lines.append(
                f"Item {it['ref']} is {cue}; its follow-up falls due {it['due_date']} and the next action is set for {it['next_action_date']}."
            )
    else:
        lines.append(f"Packet for the clerk desk ({as_of_label.lower()} {facts['as_of']}).")
        lines.append("Document A lists the correspondence items:")
        for it in items:
            cue = pick(OPEN_CUES if it["status"] == "open" else CLOSED_CUES, seed, n, it["ref"] + "q")
            lines.append(f"- ref {it['ref']}, state: {cue}, due {it['due_date']}, next action {it['next_action_date']}")
        lines.append("Document B is the cover note; please reconcile before the next meeting.")
    text = "\n".join(lines)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    a = ap.parse_args()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        row = {
            "id": f"d-s{a.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
