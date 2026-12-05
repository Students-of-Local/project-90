import argparse
import hashlib
import json

TOPICS = [
    "a convoy of refrigerated trucks crossed the northern checkpoint overnight",
    "the warehouse on Quarry Lane is being used to store fertilizer",
    "a courier named in the tip left the harbor district by ferry",
    "the cell leader met a broker at the Alder Hotel",
    "a shipment of radio equipment cleared the port of Veldmar",
    "the suspect vehicle is a grey panel van with a cracked mirror",
    "the safehouse on Marl Street was vacated last weekend",
    "a wire transfer was routed through a shell firm in Corvane",
    "the group plans a rally at the old rail depot",
    "two members entered the country on tourist visas",
    "the contact phone was activated near the Ostrel bridge",
    "the fuel depot at Kessin was inspected by the group",
    "a forged customs stamp was used on the manifest",
    "the broker travels every month to the lakeside town of Hable",
    "the drone sighting over the substation was staged",
    "the leader's brother manages the cargo office",
    "the meeting was moved to the second week of the month",
    "the bank branch on Fenner Road processed the deposits",
]

RID_PREFIX = ["IR", "RPT", "INTREP", "KIR", "SIR"]
SRC_STYLES = [
    ["S-{}", 100, 899],
    ["SIGINT-{}", 10, 99],
    ["OSINT-{}", 1000, 9999],
    ["SRC-{}", 10, 99],
    ["IMINT-{}", 100, 999],
]
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

CUES = {
    "validated": ["confirmed by {s}", "corroborated by {s}", "matches {s}"],
    "contradicted": ["contradicted by {s}", "refuted by {s}", "conflicts with {s}"],
    "unconfirmed": ["no mention in {s}", "not addressed in {s}", "unconfirmed in {s}"],
}
VERDICTS = ["validated", "contradicted", "unconfirmed"]


def H(seed, n, k):
    d = hashlib.sha256(f"{seed}-{n}-{k}".encode()).hexdigest()
    return int(d[:12], 16)


def build(seed, n):
    h = lambda k: H(seed, n, k)
    rid = "%s-%d" % (RID_PREFIX[h(1) % 5], 1000 + h(2) % 9000)
    nclaims = 1 + h(3) % 5
    if n % 10 == 0:
        nclaims = 1
    # topics
    order = sorted(range(len(TOPICS)), key=lambda i: H(seed, n, 100 + i))
    topics = [TOPICS[i] for i in order[:nclaims]]
    cstyle = h(4) % 3
    cids = []
    for i in range(nclaims):
        if cstyle == 0:
            cids.append("C%d" % (i + 1))
        elif cstyle == 1:
            cids.append("CL-%02d" % (i + 1))
        else:
            cids.append("A%d" % (i + 1))
    # sources
    st = SRC_STYLES[h(5) % len(SRC_STYLES)]
    k = 1 + h(6) % nclaims
    pool = []
    used = set()
    j = 0
    while len(pool) < k:
        num = st[1] + H(seed, n, 200 + j) % (st[2] - st[1] + 1)
        j += 1
        sid = st[0].format(num)
        if sid not in used:
            used.add(sid)
            pool.append(sid)
    sids = [pool[i % k] for i in range(nclaims)]
    # verdicts
    mode = n % 5
    vs = []
    for i in range(nclaims):
        if mode == 1:
            v = "validated"
        elif mode == 2:
            v = "contradicted"
        elif mode == 3:
            v = "unconfirmed"
        else:
            v = VERDICTS[(h(300 + i) + i) % 3]
        vs.append(v)
    if nclaims >= 2 and len(set(vs)) == 1 and mode in (0, 4):
        vs[0] = VERDICTS[(VERDICTS.index(vs[0]) + 1) % 3]
    phrases = []
    for i in range(nclaims):
        opts = CUES[vs[i]]
        phrases.append(opts[h(400 + i) % 3].format(s=sids[i]))
    date = "%d %s" % (1 + h(7) % 28, MONTHS[h(8) % 12])
    cnt = k
    cw = h(9) % 3
    if cw == 0:
        cline = "Sources consulted: %d" % cnt
    elif cw == 1:
        cline = "%d other source%s %s consulted." % (cnt, "" if cnt == 1 else "s", "was" if cnt == 1 else "were")
    else:
        cline = "Number of other sources checked: %d" % cnt
    first = h(10) % 2 == 0
    layout = (h(11) + n) % 3
    lab = h(12) % 2
    lines = []
    if layout == 0:
        hdr = "%s | analyst desk validation log | %s" % (rid, date) if first else "Validation log, desk 4, %s, covering known report %s" % (date, rid)
        lines.append(hdr)
        lines.append("Claim | Assertion in report | %s" % ("Result" if lab else "Check against source"))
        for i in range(nclaims):
            lines.append("%s | %s | %s" % (cids[i], topics[i], phrases[i]))
        lines.append(cline)
        lines.append("Reviewer note: handle per desk standing instructions.")
    elif layout == 1:
        if first:
            lines.append("%s was received on %s and is being checked against other holdings." % (rid, date))
        else:
            lines.append("On %s the desk pulled known report %s and checked it against other holdings." % (date, rid))
        for i in range(nclaims):
            verb = "Checking" if i % 2 == 0 else "Next,"
            lines.append("%s %s (%s) gave this: %s." % (verb, cids[i], topics[i], phrases[i]))
        lines.append(cline)
    else:
        lines.append("--- Document 1: Known report ---")
        if first:
            lines.append("%s, filed %s. Assertions:" % (rid, date))
        else:
            lines.append("Filed %s under reference %s. Assertions:" % (date, rid))
        for i in range(nclaims):
            lines.append("%s: %s" % (cids[i], topics[i]))
        lines.append("--- Document 2: Cross-check notes ---")
        for i in range(nclaims):
            lines.append("%s -> %s" % (cids[i], phrases[i]))
        lines.append("--- Document 3: Tasking memo ---")
        lines.append(cline)
        lines.append("Prepare the validation summary for the duty supervisor.")
    text = "\n".join(lines)
    facts = {
        "report_id": rid,
        "claims": [{"claim_id": cids[i], "source_id": sids[i], "verdict": vs[i]} for i in range(nclaims)],
        "corroborating_sources": cnt,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = " ".join(text.lower().split())
        tries = 0
        while key in seen:
            tries += 1
            text, facts = build(a.seed * 1000 + tries, n)
            key = " ".join(text.lower().split())
        seen.add(key)
        row = {"id": "d-s%d-t894-%02d" % (a.seed, n), "sample_no": 894, "input": text, "facts": facts}
        print(json.dumps(row))


main()
