import argparse
import hashlib
import json
import datetime
import sys

ACTIONS = ["transcribe", "type", "proofread", "distribute", "file", "schedule"]
CUES = {
    "transcribe": ["transcribe", "dictation"],
    "type": ["type", "typing"],
    "proofread": ["proofread", "proofing"],
    "distribute": ["distribute", "distribution"],
    "file": ["file", "filing"],
    "schedule": ["schedule", "appointment"],
}
VP = {
    "transcribe": ["transcribe the recorded notes on {s}", "take the dictation for {s} and write it up"],
    "type": ["type up {s} from the handwritten draft", "typing of {s} from the draft"],
    "proofread": ["proofread {s} before it goes out", "proofing of {s} before signature"],
    "distribute": ["distribute {s} to the parties", "distribution of {s} to the parties"],
    "file": ["file {s} in the records room", "filing of {s} in the records room"],
    "schedule": ["schedule {s} on the calendar", "appointment for {s} on the calendar"],
}
LABELS = {
    "transcribe": ["pages", "pp"],
    "type": ["pages", "pp"],
    "proofread": ["pages"],
    "distribute": ["copies", "recipients"],
    "file": ["copies", "pages"],
    "schedule": ["attendees", "participants"],
}
SING = {"pages": "page", "copies": "copy", "recipients": "recipient",
        "attendees": "attendee", "participants": "participant", "pp": "pp"}
NAMES = ["Harbor Supply Co", "Ridge", "Alder Creek", "Pinewood Holdings LLC", "Marlow",
         "Fenwick Bakery", "Calder Street", "Oakmont Dental", "Tidewater Freight", "Juniper Lane",
         "Sable Ridge Farms", "Kestrel Auto", "Lakeview Tenants Assoc", "Northgate Cafe",
         "Willow Park", "Granite Works Inc", "Ostrander", "Quill Printing Co", "Dunmore",
         "Ashby Roofing", "Copperfield Market", "Silverton", "Thornbury Towing", "Mapleton Diner",
         "Redfern Pharmacy", "Linden Hall"]
SUFFIX = ["Order", "Notice", "Hearing", "Summons", "Permit Application", "Letter", "Renewal",
          "License", "Subpoena", "Motion", "Complaint", "Citation", "Agenda", "Minutes",
          "Certificate", "Variance Request", "Judgment"]
PREFIX = ["OF", "CL", "LIC", "MC", "CT", "REQ", "WK"]
NOTES = ["urgent", "walk-in", "mailed copy", "hold for signature", "per supervisor",
         "second request", "courtesy copy", "routine", "counter drop-off", "from chambers"]
SENDERS = ["Records desk", "Judge's chambers", "License counter", "Traffic division",
           "Permits office", "Front window", "Municipal court intake", "City manager's office"]
OFFICES = ["Marlow County Court Clerk", "Dunmore Municipal Clerk", "Fenwick License Bureau",
           "Ashby Town Clerk", "Calder District Court Clerk"]
PREAMBLES = ["Morning batch for the records window. ", "Clerk's office worklist for the counter. ",
             "Here is today's batch for the front desk. ", "Worklist handed over from the previous shift. "]
CLOSERS = [" Initial each item when finished.", " Return the sheet to the supervisor at close.",
           " Anything unclear goes back to the requester.", ""]


def H(seed, n, att, tag, mod):
    s = hashlib.sha256(f"{seed}-{n}-{att}-{tag}".encode()).hexdigest()
    return int(s[:12], 16) % mod


def perm(seed, n, att, tag, lst):
    return sorted(lst, key=lambda x: hashlib.sha256(f"{seed}-{n}-{att}-{tag}-{x}".encode()).hexdigest())


def fmtnum(num, comma):
    if comma and num >= 1000:
        return f"{num:,}"
    return str(num)


def build_items(seed, n, att):
    k = 2 + H(seed, n, att, "k", 4)
    pre = PREFIX[H(seed, n, att, "pre", len(PREFIX))]
    num = 100 + H(seed, n, att, "idn", 700)
    a0 = H(seed, n, att, "a0", 6)
    step = [1, 5, 2][H(seed, n, att, "step", 3)]
    base = datetime.date(2025, 1, 1) + datetime.timedelta(days=H(seed, n, att, "d0", 900))
    items = []
    used = set()
    for j in range(k):
        a = ACTIONS[(a0 + j * step) % 6]
        t = f"s{j}"
        for q in range(50):
            nm = NAMES[H(seed, n, att, t + "nm" + str(q), len(NAMES))]
            sf = SUFFIX[H(seed, n, att, t + "sf" + str(q), len(SUFFIX))]
            subj = nm + " " + sf
            if subj not in used:
                used.add(subj)
                break
        num += 1 + H(seed, n, att, t + "inc", 9)
        d = base + datetime.timedelta(days=j * 2 + H(seed, n, att, t + "dd", 6))
        r = H(seed, n, att, t + "cr", 100)
        if a == "schedule":
            cnt = 1 + H(seed, n, att, t + "c", 6)
        elif a in ("distribute", "type", "transcribe") and r < 14:
            cnt = 1000 + H(seed, n, att, t + "c", 2000)
        else:
            cnt = 1 + H(seed, n, att, t + "c", 30)
        labs = LABELS[a]
        ini = chr(65 + H(seed, n, att, t + "i1", 26)) + chr(65 + H(seed, n, att, t + "i2", 26))
        items.append({
            "id": f"{pre}-{num}", "action": a, "ci": H(seed, n, att, t + "ci", 2),
            "s": subj, "date": d.isoformat(), "count": cnt,
            "label": labs[H(seed, n, att, t + "lb", len(labs))],
            "qs": H(seed, n, att, t + "qs", 3) == 0,
            "clerk": ini, "note": NOTES[H(seed, n, att, t + "nt", len(NOTES))],
        })
    return items


def cnt_phrase(it, comma):
    v = fmtnum(it["count"], comma)
    if it["qs"]:
        return f"qty {v}"
    lab = SING[it["label"]] if it["count"] == 1 else it["label"]
    return f"{v} {lab}"


def vp(it):
    return VP[it["action"]][it["ci"]].format(s=it["s"])


def render_table(seed, n, att, items, comma):
    hid = ["Item", "Ref", "ID", "Item no."][H(seed, n, att, "hid", 4)]
    htask = ["Task", "Action", "Service"][H(seed, n, att, "htask", 3)]
    hdoc = ["Document", "Subject", "Matter"][H(seed, n, att, "hdoc", 3)]
    hdate = ["Date", "Due", "Dated"][H(seed, n, att, "hdate", 3)]
    hq = ["Qty", "Count", "Pages/copies/recipients"][H(seed, n, att, "hq", 3)]
    cols = ["id", "task", "doc", "date", "qty"]
    extra = H(seed, n, att, "extra", 3)
    if extra in (0, 2):
        cols.append("clerk")
    if extra in (1, 2):
        cols.append("note")
    cols = perm(seed, n, att, "cols", cols)
    heads = {"id": hid, "task": htask, "doc": hdoc, "date": hdate, "qty": hq,
             "clerk": "Clerk", "note": "Remarks"}
    lines = [OFFICES[H(seed, n, att, "off", len(OFFICES))] + " daily worklist"]
    lines.append(" | ".join(heads[c] for c in cols))
    for it in items:
        cell = {"id": it["id"], "task": CUES[it["action"]][it["ci"]], "doc": it["s"],
                "date": it["date"], "qty": fmtnum(it["count"], comma),
                "clerk": it["clerk"], "note": it["note"]}
        lines.append(" | ".join(cell[c] for c in cols))
    if H(seed, n, att, "foot", 2):
        lines.append("End of list. Report any gaps to the supervisor.")
    return "\n".join(lines)


def render_prose(seed, n, att, items, comma):
    sfirst = H(seed, n, att, "sfirst", 2) == 0
    out = ""
    if not sfirst:
        out += PREAMBLES[H(seed, n, att, "pre", len(PREAMBLES))]
    sents = []
    for j, it in enumerate(items):
        c = cnt_phrase(it, comma)
        if j == 0 and sfirst:
            noun = CUES[it["action"]][1]
            sents.append(f"{it['s']} ({it['id']}): {noun} request, dated {it['date']}, {c}.")
            continue
        f = H(seed, n, att, f"fr{j}", 4)
        if f == 0:
            sents.append(f"Item {it['id']}: {vp(it)}; {c}; date {it['date']}.")
        elif f == 1:
            sents.append(f"For {it['id']} ({it['date']}), {vp(it)}, covering {c}.")
        elif f == 2:
            sents.append(f"Ref {it['id']} dated {it['date']} - {vp(it)} ({c}).")
        else:
            sents.append(f"On {it['date']}, the clerk has {it['id']} to handle: {vp(it)}, {c}.")
    out += " ".join(sents)
    out += CLOSERS[H(seed, n, att, "close", len(CLOSERS))]
    return out


def render_packet(seed, n, att, items, comma):
    fields = perm(seed, n, att, "flds", ["From", "Re", "Ref", "Date", "Request", "Qty"])
    lre = ["Re", "Subject", "Matter"][H(seed, n, att, "lre", 3)]
    lref = ["Ref", "Item", "No."][H(seed, n, att, "lref", 3)]
    ldate = ["Date", "Due", "Dated"][H(seed, n, att, "ldate", 3)]
    nounreq = H(seed, n, att, "nounreq", 2) == 0
    blocks = []
    if H(seed, n, att, "hdr", 2):
        blocks.append("Inbox for the clerk's desk, memos as received.")
    for j, it in enumerate(items):
        sender = SENDERS[H(seed, n, att, f"snd{j}", len(SENDERS))]
        v = fmtnum(it["count"], comma)
        if nounreq:
            req = "Request: " + CUES[it["action"]][it["ci"]]
        else:
            req = "Request: " + vp(it)
        if it["qs"]:
            ql = "Qty: " + v
        else:
            ql = it["label"].capitalize() + ": " + v
        lines = {"From": "From: " + sender, "Re": f"{lre}: {it['s']}",
                 "Ref": f"{lref}: {it['id']}", "Date": f"{ldate}: {it['date']}",
                 "Request": req, "Qty": ql}
        blocks.append(f"MEMO {chr(65 + j)}\n" + "\n".join(lines[f] for f in fields))
    return "\n\n".join(blocks)


def make_row(seed, n, att):
    items = build_items(seed, n, att)
    comma = H(seed, n, att, "comma", 2) == 0
    layout = (n + seed) % 3
    if layout == 0:
        text = render_table(seed, n, att, items, comma)
    elif layout == 1:
        text = render_prose(seed, n, att, items, comma)
    else:
        text = render_packet(seed, n, att, items, comma)
    facts = {"items": [{"item_id": it["id"], "action": it["action"], "subject": it["s"],
                        "date": it["date"], "count": it["count"]} for it in items]}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        att = 0
        while True:
            text, facts = make_row(a.seed, n, att)
            key = " ".join(text.lower().split())
            if key not in seen:
                seen.add(key)
                break
            att += 1
        row = {"id": f"d-s{a.seed}-t1255-{n:02d}", "sample_no": 1255,
               "input": text, "facts": facts}
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
