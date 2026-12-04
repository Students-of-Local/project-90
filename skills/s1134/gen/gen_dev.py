import argparse
import hashlib
import json
import datetime

STATES = ["awaiting_review", "revisions_requested", "approved"]
CUES = {
    "awaiting_review": ["sent for review", "awaiting review", "pending review"],
    "revisions_requested": ["revisions requested", "changes requested", "returned for edits"],
    "approved": ["approved", "sign-off received", "cleared for print"],
}

STEMS = ["Harbor", "Pinecrest", "Alder", "Bluebell", "Copperfield", "Northgate", "Lantern",
         "Redwood", "Summit", "Maple Row", "Tidewater", "Ironwood", "Kestrel", "Foxglove", "Larkspur"]
TYPES = ["Supply", "Dental", "Bakery", "Realty", "Outfitters", "Hardware", "Travel", "Printing",
         "Logistics", "Textiles", "Gardens", "Optics"]
SUFFIX = ["Co", "Ltd", "Inc", "LLC", "Group", "Partners"]
JOB_A = ["Spring", "Autumn", "Summer Sale", "Annual", "Winter", "Grand Opening", "Q3", "Members",
         "Holiday", "Fall Season", "Spring Semester", "Anniversary"]
JOB_B = ["Catalog Layout", "Brochure", "Newsletter", "Menu Redesign", "Report", "Event Poster",
         "Course Handbook", "Trade Show Flyer", "Price List", "Investor Update", "Mailer", "Program Booklet"]
OPS = ["Dana K", "Ravi P", "Mei L", "Tomas R", "Ines V", "Colm B", "Yara S", "Owen T"]
VERBS = ["Enlarge", "Reduce", "Move", "Replace", "Recolor", "Align", "Crop", "Rewrite", "Reorder", "Tighten"]
OBJS = ["the product callouts", "the cover photo", "the footer logo", "the pull quote", "the price table",
        "the sidebar headings", "the caption text", "the page numbers", "the contact block", "the chart legend"]
TAILS = ["on page {p}.", "to match the brand palette.", "so nothing crosses the gutter.",
         "before the next proof.", "in the second column.", "by two points.", "on the back cover.",
         "and recheck the bleed on page {p}."]
COUNT_LABELS = ["Revision rounds", "Rev count", "Revisions so far", "Feedback rounds"]
STATUS_LABELS = ["Review status", "Proof status", "State", "Status"]
CLIENT_LABELS = ["Client", "Client", "Client name"]
STATIONS = ["Station 2", "Station 5", "Bay C", "Desk 7", "Proof room"]


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def pick(lst, seed, n, tag):
    return lst[H(seed, n, tag) % len(lst)]


def num(x, seed, n, tag):
    if x >= 1000 and H(seed, n, tag) % 2 == 0:
        return f"{x:,}"
    return str(x)


def make_instrs(seed, n, count):
    out = []
    used = set()
    salt = 0
    while len(out) < count:
        v = pick(VERBS, seed, n, f"v{salt}")
        o = pick(OBJS, seed, n, f"o{salt}")
        t = pick(TAILS, seed, n, f"t{salt}").format(p=2 + H(seed, n, f"p{salt}") % 40)
        s = f"{v} {o} {t}"
        salt += 1
        if s in used:
            continue
        used.add(s)
        out.append(s)
    return out


def build(seed, n):
    state = STATES[(n + seed) % 3]
    layout = (n // 3 + seed) % 3
    cue = pick(CUES[state], seed, n, "cue")
    if state == "revisions_requested":
        c = 1 + H(seed, n, "cnt") % 5
    else:
        c = H(seed, n, "cnt") % 5
    job = pick(JOB_A, seed, n, "ja") + " " + pick(JOB_B, seed, n, "jb")
    client = (pick(STEMS, seed, n, "cs") + " " + pick(TYPES, seed, n, "ct") + " "
              + pick(SUFFIX, seed, n, "cx"))
    no = f"{pick(['J', 'JT', 'T'], seed, n, 'pre')}-{20000 + H(seed, n, 'no') % 9000}"
    op = pick(OPS, seed, n, "op")
    st = pick(STATIONS, seed, n, "st")
    pages = 8 + 2 * (H(seed, n, "pg") % 45)
    run = 500 + 250 * (H(seed, n, "run") % 190)
    run_s = num(run, seed, n, "runfmt")
    clabel = pick(COUNT_LABELS, seed, n, "cl")
    slabel = pick(STATUS_LABELS, seed, n, "sl")
    cllabel = pick(CLIENT_LABELS, seed, n, "cll")

    instrs = make_instrs(seed, n, c + 1)
    d = datetime.date(2025, 1, 6) + datetime.timedelta(days=H(seed, n, "base") % 400)
    step = [0]

    def adv():
        step[0] += 1
        return d + datetime.timedelta(days=0)

    cur = [d]

    def nxt():
        step[0] += 1
        cur[0] = cur[0] + datetime.timedelta(days=1 + H(seed, n, f"step{step[0]}") % 6)
        return cur[0].isoformat()

    entries = []
    entries.append(("brief", cur[0].isoformat(), instrs[0]))
    for i in range(1, c + 1):
        entries.append(("proof", nxt(), f"v{i}"))
        entries.append(("feedback", nxt(), instrs[i]))
    if state in ("awaiting_review", "approved"):
        entries.append(("proof", nxt(), f"v{c + 1}"))
        entries.append(("status", nxt(), cue))
    latest_instruction = instrs[c]
    latest_date = entries[-1][1]

    jobno_sep = pick([" - ", ": "], seed, n, "sep")
    po = 70000 + H(seed, n, "po") % 29999

    if layout == 0:
        if H(seed, n, "comb") % 2 == 0:
            jobfield = f"Job {no}{jobno_sep}{job}"
            items = [jobfield]
        else:
            items = [f"Job no: {no}", f"Title: {job}"]
        items += [f"{cllabel}: {client}", f"Operator: {op}", f"Station: {st}",
                  f"Pages: {pages}", f"Print run: {run_s}", f"PO {po}",
                  f"{slabel}: {cue}", f"{clabel}: {c}"]
        r = H(seed, n, "rot") % len(items)
        items = items[r:] + items[:r]
        lines = ["JOB TICKET - DESKTOP PUBLISHING"]
        for k in range(0, len(items), 3):
            lines.append(" | ".join(items[k:k + 3]))
        lines.append("")
        lines.append("Date | Source | Entry")
        for kind, dt, t in entries:
            if kind == "brief":
                lines.append(f"{dt} | Brief | {t}")
            elif kind == "proof":
                lines.append(f"{dt} | Proof | Proof {t} up on the review monitor")
            elif kind == "feedback":
                lines.append(f"{dt} | Client feedback | {t}")
            else:
                lines.append(f"{dt} | Status | Marked {t}")
        text = "\n".join(lines)
    elif layout == 1:
        v = H(seed, n, "pv") % 3
        if v == 0:
            intro = (f"{job} is job {no} for {client}, a {pages}-page piece with a print run of "
                     f"{run_s}, worked by {op} at {st}.")
        elif v == 1:
            intro = (f"{client} is the client on job {no}, titled {job}; {op} has it at {st}, "
                     f"{pages} pages, run of {run_s}.")
        else:
            intro = (f"Desk note from {op} at {st}: job {no} is {job} for client {client}, "
                     f"{pages} pages, print run {run_s}.")
        parts = [intro, f"The {slabel.lower()} on the ticket reads {cue}.", f"{clabel}: {c}."]
        for kind, dt, t in entries:
            if kind == "brief":
                parts.append(f"On {dt} the brief came in: \"{t}\"")
            elif kind == "proof":
                parts.append(f"Proof {t} went up on the review monitor on {dt}.")
            elif kind == "feedback":
                parts.append(f"On {dt} the client replied: \"{t}\"")
            else:
                parts.append(f"On {dt} the status line was set to {t}.")
        text = " ".join(parts)
    else:
        lines = ["--- JOB TICKET ---"]
        items = [f"Job: {no}{jobno_sep}{job}", f"{cllabel}: {client}", f"Operator: {op} ({st})",
                 f"Pages: {pages}, qty {run_s}", f"{slabel}: {cue}", f"{clabel}: {c}"]
        r = H(seed, n, "rot") % 3
        items = items[r:] + items[:r]
        lines += items
        lines.append("")
        lines.append("--- PROOF LOG ---")
        notes = []
        for kind, dt, t in entries:
            if kind == "brief":
                lines.append(f"{dt} brief received, see client notes")
                notes.append(f"{dt} {t}")
            elif kind == "proof":
                lines.append(f"{dt} proof {t} posted to the review monitor")
            elif kind == "feedback":
                lines.append(f"{dt} feedback logged, see client notes")
                notes.append(f"{dt} {t}")
            else:
                lines.append(f"{dt} Marked {t}")
        lines.append("")
        lines.append("--- CLIENT NOTES (as received) ---")
        lines += notes
        text = "\n".join(lines)

    facts = {
        "job_name": job,
        "client": client,
        "review_state": state,
        "revision_count": c,
        "latest_instruction": latest_instruction,
        "latest_date": latest_date,
    }
    return {"id": f"d-s{seed}-t1134-{n:02d}", "sample_no": 1134, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for n in range(a.per_task):
        print(json.dumps(build(a.seed, n)))


if __name__ == "__main__":
    main()
