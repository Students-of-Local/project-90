import argparse
import hashlib
import json
import datetime

D = datetime.date
TD = datetime.timedelta


def H(seed, n, tag, mod):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return int(h[:12], 16) % mod


def pick(seed, n, tag, seq):
    return seq[H(seed, n, tag, len(seq))]


CATALOG = [
    {"name": "Home address", "opt": False, "text": True, "vals": ["412 Larkspur Lane", "88 Harbor Street Apt 4", "17 Quarry Road", "905 Elm Court", "63 Mill Pond Way", "2210 Juniper Avenue", "31 Orchard Terrace Unit 2"]},
    {"name": "Mailing address", "opt": False, "text": True, "vals": ["PO Box 118, Alder Falls", "PO Box 2290, Alder Falls", "14 Sutter Row", "77 Cobble Lane"]},
    {"name": "Birth date", "opt": False, "text": False, "vals": ["2015-03-12", "2015-03-21", "2014-11-05", "2014-05-11", "2016-01-30", "2016-10-03"]},
    {"name": "Legal name", "opt": False, "text": True, "vals": ["Liam Okafor-Reyes", "Liam Okafor Reyes", "Mara Delgado Finch", "Mara Delgado-Finch", "Noor Haddad", "Noor Hadad", "Tobias Lindqvist", "Tobias Lindquist"]},
    {"name": "Guardian name", "opt": False, "text": True, "vals": ["Priya Nair", "Priya Nayar", "Marcus Bell", "Marcus Bello", "Elena Voss", "Helena Voss"]},
    {"name": "Parent phone", "opt": False, "text": False, "vals": ["555-0142", "555-0177", "555-0193", "555-0108", "555-0164"]},
    {"name": "Emergency contact phone", "opt": False, "text": False, "vals": ["555-0121", "555-0134", "555-0186", "555-0159"]},
    {"name": "Immunization record", "opt": False, "text": True, "vals": ["Up to date", "Booster due", "Exemption on file", "Second MMR missing"]},
    {"name": "Allergy note", "opt": False, "text": True, "vals": ["Peanuts", "Peanuts and shellfish", "Penicillin", "None known", "Bee stings"]},
    {"name": "Previous school", "opt": False, "text": True, "vals": ["Cedar Glen School", "Willow Run Elementary", "St. Anselm Academy", "Harper Creek School"]},
    {"name": "Primary language", "opt": False, "text": True, "vals": ["English", "Spanish", "Vietnamese", "Somali", "Arabic"]},
    {"name": "Enrollment date", "opt": False, "text": False, "vals": ["2025-08-18", "2025-08-25", "2024-09-03", "2023-08-28"]},
    {"name": "Parent email", "opt": False, "text": False, "vals": ["r.nair@mailhost.example", "rnair@mailhost.example", "d.ortiz@post.example", "dortiz@post.example"]},
    {"name": "Medical alert", "opt": False, "text": True, "vals": ["Asthma inhaler at school", "Asthma, no inhaler", "Seizure plan filed", "None"]},
    {"name": "Custody notation", "opt": False, "text": True, "vals": ["Both parents", "Mother only", "Father only", "Grandmother guardian"]},
    {"name": "Bus number", "opt": True, "text": True, "vals": ["Bus 14", "Bus 22", "Bus 9", "Walker"]},
    {"name": "Library card number", "opt": True, "text": False, "vals": ["LC-40418", "LC-51277", "LC-30956"]},
    {"name": "Homeroom", "opt": True, "text": True, "vals": ["Room 12", "Room 7", "Room 18"]},
    {"name": "Photo release", "opt": True, "text": True, "vals": ["Yes", "No", "Yes for yearbook only"]},
    {"name": "Lunch account number", "opt": True, "text": False, "vals": ["L-88213", "L-90417", "L-77305"]},
    {"name": "After-care program", "opt": True, "text": True, "vals": ["Sunrise Club", "Kids Corner", "Garden Hour"]},
]

KINDS = [
    ("same_official", "any"), ("case_form", "text"), ("no_source", "any"),
    ("add_official", "any"), ("add_form", "any"), ("update_form", "any"),
    ("correct_official", "any"), ("update_official_new", "any"),
    ("request_missing", "req"), ("leave_blank", "opt"),
    ("verify_present", "any"), ("verify_blank", "req"),
    ("stale_form", "any"), ("opt_informal", "opt"),
]
CLEAN = [("same_official", "any"), ("leave_blank", "opt"), ("no_source", "any"), ("case_form", "text")]

REQ_CUES = {
    "law": ["required by state law", "state law requires"],
    "district_policy": ["district policy", "required by district policy"],
    "regulation": ["administrative regulation", "required by regulation"],
    "optional": ["optional", "not required"],
}
FORM_CUES = ["parent form", "guardian form", "form signed by parent", "family update form"]
INFORMAL_CUES = ["informal note", "student said", "verbal report", "unsigned sticky note"]
NONE_CUES = ["no document received", "none received"]

REQUESTERS = ["parent_or_guardian", "school_official", "new_school", "court_order", "outside_party"]
CONSENTS = ["consent_on_file", "no_consent"]
COMBOS = [(r, c) for r in REQUESTERS for c in CONSENTS]
CONSENT_CUES = {
    "consent_on_file": ["signed consent on file", "consent form received"],
    "no_consent": ["no consent form", "no consent"],
}

DOCS = ["Transcript copy", "Attendance summary", "Progress report", "Reading scores", "Report card copy",
        "Health screening results", "Cumulative file copy", "Discipline history", "Immunization record copy"]
FIRSTS = ["Dana", "Jonas", "Imani", "Teo", "Lucia", "Ravi", "Hana", "Oskar"]
SURNAMES = ["Duval", "Whitlock", "Ferreira", "Okoye", "Lindgren", "Castellano", "Brandt"]
SCHOOLS2 = ["Pinecrest Academy", "Lakeview Elementary", "Harbor Day School", "Ridgemont School"]
OUTSIDE = [
    ("tutoring center", "Brightpath Tutoring"),
    ("community agency", "Eastside Youth Services"),
    ("outside organization", "Maple Rec League"),
    ("relative, not a guardian", "{first}'s aunt"),
]
COUNTIES = ["Marlow", "Teller", "Ashby", "Corbin"]
SCHOOLS = ["Alder Falls", "Birchwood", "Cobalt Ridge", "Dunmore", "Eastgate", "Fernhill"]
TEACHERS = ["Ms. Ibarra", "Mr. Kessler", "Ms. Adeyemi", "Mr. Lund", "Ms. Tran", "Mr. Rowe"]
WINDOWS = [
    "Response window: families have {d} calendar days to return missing or disputed items.",
    "Return window for missing or disputed paperwork: {d} calendar days from the review.",
    "Families get {d} days to send back anything missing or in dispute.",
]
INITIALS = ["KT", "MB", "RS", "JL", "AO"]


def cap(s):
    return s[0].upper() + s[1:]


def pick_field(ptype, used, seed, n, tag):
    def ok(f):
        if f["name"] in used:
            return False
        if ptype == "req":
            return not f["opt"]
        if ptype == "opt":
            return f["opt"]
        if ptype == "text":
            return f["text"]
        return True
    cands = [f for f in CATALOG if ok(f)]
    if not cands:
        cands = [f for f in CATALOG if f["name"] not in used]
    return cands[H(seed, n, tag, len(cands))]


def build_item(kind, f, review, seed, n, j):
    vals = f["vals"]
    L = len(vals)
    a = H(seed, n, f"va{j}", L)
    b = (a + 1 + H(seed, n, f"vb{j}", L - 1)) % L
    v1, v2 = vals[a], vals[b]
    start = D(2025, 8, 12)
    span = (review - start).days
    ed = start + TD(H(seed, n, f"ed{j}", min(60, span - 15)))
    days_after = (review - ed).days

    def newer():
        return ed + TD(2 + H(seed, n, f"nw{j}", days_after - 3))

    def older():
        return ed - TD(3 + H(seed, n, f"ol{j}", 40))

    def anyd():
        s0 = D(2025, 8, 1)
        return s0 + TD(H(seed, n, f"an{j}", (review - TD(1) - s0).days))

    blank, none = "[blank]", "[none]"
    if kind == "same_official":
        fe, fd, st, sv, sd = v1, ed, "official_document", v1, older()
    elif kind == "case_form":
        low = v1.lower()
        fe, fd, st, sv, sd = v1, ed, "family_form", (low if low != v1 else v1.upper()), newer()
    elif kind == "no_source":
        fe, fd, st, sv, sd = v1, ed, "none", none, none
    elif kind == "add_official":
        fe, fd, st, sv, sd = blank, blank, "official_document", v1, anyd()
    elif kind == "add_form":
        fe, fd, st, sv, sd = blank, blank, "family_form", v1, anyd()
    elif kind == "update_form":
        fe, fd, st, sv, sd = v1, ed, "family_form", v2, newer()
    elif kind == "correct_official":
        fe, fd, st, sv, sd = v1, ed, "official_document", v2, older()
    elif kind == "update_official_new":
        fe, fd, st, sv, sd = v1, ed, "official_document", v2, newer()
    elif kind == "request_missing":
        fe, fd, st, sv, sd = blank, blank, "none", none, none
    elif kind == "leave_blank":
        fe, fd, st, sv, sd = blank, blank, "none", none, none
    elif kind == "verify_present":
        fe, fd, st, sv, sd = v1, ed, "informal_note", v2, newer()
    elif kind == "verify_blank":
        fe, fd, st, sv, sd = blank, blank, "informal_note", v1, anyd()
    elif kind == "stale_form":
        fe, fd, st, sv, sd = v1, ed, "family_form", v2, older()
    else:  # opt_informal
        fe, fd, st, sv, sd = blank, blank, "informal_note", v1, anyd()
    if f["opt"]:
        req = "optional"
    else:
        req = pick(seed, n, "rq" + f["name"], ["law", "district_policy", "regulation", "law"])
    fd = fd if isinstance(fd, str) else fd.isoformat()
    sd = sd if isinstance(sd, str) else sd.isoformat()
    item = {"field": f["name"], "requirement": req, "file_entry": fe, "file_entry_date": fd,
            "source_type": st, "source_value": sv, "source_date": sd}
    rp = pick(seed, n, f"rp{j}", REQ_CUES[req])
    if st == "official_document":
        if f["name"] == "Birth date":
            sp = "birth certificate"
        elif f["name"] in ("Previous school", "Enrollment date"):
            sp = "transfer records"
        else:
            sp = "official document"
    elif st == "family_form":
        sp = pick(seed, n, f"sp{j}", FORM_CUES)
    elif st == "informal_note":
        sp = pick(seed, n, f"sp{j}", INFORMAL_CUES)
    else:
        sp = pick(seed, n, f"sp{j}", NONE_CUES)
    return item, rp, sp


def build_request(seed, n, j, rn, requester, consent):
    doc = pick(seed, n, f"dc{j}", DOCS)
    first = pick(seed, n, f"fn{j}", FIRSTS)
    if requester == "parent_or_guardian":
        label = f"R-{rn} {doc} for {first}'s family"
        rp = pick(seed, n, f"qp{j}", ["parent", "legal guardian"])
    elif requester == "school_official":
        sur = pick(seed, n, f"sn{j}", SURNAMES)
        title = pick(seed, n, f"tt{j}", ["Mr.", "Ms.", "Dr."])
        label = f"R-{rn} {doc} for {title} {sur}"
        rp = pick(seed, n, f"qp{j}", ["principal", "school counselor", "district staff with educational interest"])
    elif requester == "new_school":
        sc = pick(seed, n, f"s2{j}", SCHOOLS2)
        label = f"R-{rn} {doc} for {sc}"
        rp = pick(seed, n, f"qp{j}", [f"transferring to {sc}", "enrolling school", "receiving school"])
    elif requester == "court_order":
        co = pick(seed, n, f"co{j}", COUNTIES)
        label = f"R-{rn} {doc} demanded by {co} County family court"
        rp = pick(seed, n, f"qp{j}", ["subpoena", "court order"])
    else:
        cue, party = pick(seed, n, f"qp{j}", OUTSIDE)
        label = f"R-{rn} {doc} for {party.format(first=first)}"
        rp = cue
    cp = pick(seed, n, f"cp{j}", CONSENT_CUES[consent])
    return {"request_label": label, "requester": requester, "consent": consent}, rp, cp


def table(headers, rows, perm):
    out = [" | ".join(headers[i] for i in perm)]
    for r in rows:
        out.append(" | ".join(r[i] for i in perm))
    return out


def layout_a(c):
    s, n = c["seed"], c["n"]
    v = H(s, n, "lv", 2)
    out = []
    if v == 0:
        out.append(f"{c['sid']} | Records review {c['rd']} | {c['school']} Elementary, Grade {c['grade']}, {c['teacher']}")
    else:
        out.append(f"{c['school']} Elementary - student records check, Grade {c['grade']} ({c['teacher']}). Student ID: {c['sid']}. Review date: {c['rd']}.")
    out.append(c["window"])
    out.append("")
    out.append(pick(s, n, "t1", ["CUMULATIVE FILE - current entries", "Cumulative file printout", "What is in the cumulative folder now"]))
    hf = pick(s, n, "h1", ["Field", "Item", "Record item"])
    hb = pick(s, n, "h2", ["Requirement", "Basis", "Why required"])
    ho = pick(s, n, "h3", ["On file", "File entry", "Current entry"])
    he = pick(s, n, "h4", ["Entered", "Entry date", "Date entered"])
    rows = []
    for i, (it, rp, sp) in enumerate(c["ext"]):
        rows.append([it["field"], rp, it["file_entry"], it["file_entry_date"], f"{chr(65 + i % 6)}{i + 1}"])
    perms = [[4, 0, 1, 2, 3], [0, 2, 3, 1], [0, 1, 2, 3], [1, 0, 2, 3, 4]]
    out += table([hf, hb, ho, he, "Tab"], rows, perms[H(s, n, "p1", 4)])
    out.append("")
    out.append(pick(s, n, "t2", ["DOCUMENTS AND NOTES RECEIVED", "Intake log since the file was opened", "Paperwork that came in"]))
    h1 = pick(s, n, "g1", ["Field", "Item"])
    h2 = pick(s, n, "g2", ["Document", "Source", "Received as"])
    h3 = pick(s, n, "g3", ["Value given", "Value", "Says"])
    h4 = pick(s, n, "g4", ["Dated", "Doc date", "Date on document"])
    rows = []
    for i, (it, rp, sp) in enumerate(c["ext"]):
        rows.append([it["field"], sp, it["source_value"], it["source_date"], pick(s, n, f"in{i}", INITIALS)])
    perms = [[0, 1, 2, 3], [0, 2, 3, 1, 4], [4, 0, 1, 2, 3], [1, 0, 2, 3]]
    out += table([h1, h2, h3, h4, "Logged by"], rows, perms[H(s, n, "p2", 4)])
    out.append("")
    out.append(pick(s, n, "t3", ["RECORDS REQUESTS", "Release requests in the office", "Requests for student records"]))
    q1 = pick(s, n, "q1", ["Request", "Request and description"])
    q2 = pick(s, n, "q2", ["Asked by", "Requester", "From"])
    q3 = pick(s, n, "q3", ["Consent", "Release form", "Family consent"])
    rows = []
    for k, (rq, rp, cp) in enumerate(c["rext"]):
        rows.append([rq["request_label"], rp, cp, pick(s, n, f"qi{k}", INITIALS)])
    perms = [[0, 1, 2], [0, 2, 1], [3, 0, 1, 2]]
    out += table([q1, q2, q3, "Staff"], rows, perms[H(s, n, "p3", 3)])
    out.append("")
    out.append(f"Attendance this term: {c['abs']} absences; no discipline referrals.")
    return "\n".join(out)


def layout_b(c):
    s, n = c["seed"], c["n"]
    v = H(s, n, "lv", 2)
    if v == 0:
        intro = f"{c['sid']}: records review done on {c['rd']} for a Grade {c['grade']} student at {c['school']} Elementary. {c['window']}"
    else:
        intro = f"I went through the cumulative file for student {c['sid']} at {c['school']} Elementary on {c['rd']} (Grade {c['grade']}, {c['teacher']}). {c['window']}"
    out = [intro, ""]
    for i, (it, rp, sp) in enumerate(c["ext"]):
        if it["file_entry"] == "[blank]":
            a = f"{it['field']} ({rp}): nothing on file, file entry [blank], entered [blank]."
        else:
            a = f"{it['field']} ({rp}): file entry {it['file_entry']}, entered {it['file_entry_date']}."
        t = H(s, n, f"bt{i}", 2)
        if it["source_type"] == "none":
            b = f"Mail check: {sp} (value [none], dated [none])." if t == 0 else f"Nothing arrived ({sp}); value [none], date [none]."
        else:
            if t == 0:
                b = f"Mail check: {sp}, dated {it['source_date']}, value {it['source_value']}."
            else:
                b = f"Received {sp} on {it['source_date']}; it gives {it['source_value']}."
        out.append(a + " " + b)
    out.append("")
    out.append(pick(s, n, "bq", ["Records requests that came in:", "Release requests waiting on me:"]))
    for rq, rp, cp in c["rext"]:
        out.append(f"{rq['request_label']}: asked by {rp}; {cp}.")
    out.append("")
    out.append(f"Attendance note: {c['abs']} absences so far this term.")
    return "\n".join(out)


def layout_c(c):
    s, n = c["seed"], c["n"]
    v = H(s, n, "lv", 2)
    memo = [f"== Document: district records memo ==", f"Student {c['sid']} - review date {c['rd']}.", c["window"]]
    pr = [f"== Document: cumulative file printout ({c['school']} Elementary, Grade {c['grade']}) =="]
    for i, (it, rp, sp) in enumerate(c["ext"]):
        pr.append(f"{i + 1}. {it['field']} ({rp}). On file: {it['file_entry']}. Entered: {it['file_entry_date']}.")
    lg = [f"== Document: front office intake log ({c['teacher']}'s class) =="]
    for i, (it, rp, sp) in enumerate(c["ext"]):
        lg.append(f"{i + 1}. {it['field']}: {sp}; value {it['source_value']}; dated {it['source_date']}.")
    sl = ["== Document: records request slips =="]
    for k, (rq, rp, cp) in enumerate(c["rext"]):
        sl.append(f"Slip {k + 1}:")
        sl.append(f"  Request: {rq['request_label']}")
        sl.append(f"  Requester: {rp}")
        sl.append(f"  Consent: {cp}")
    if v == 0:
        head = [f"{c['sid']} records packet ({c['school']} Elementary)", ""]
        blocks = [pr, lg, sl, memo]
    else:
        head = [f"Records packet, {c['school']} Elementary", ""]
        blocks = [memo, sl, pr, lg]
    out = head
    for b in blocks:
        out += b
        out.append("")
    return "\n".join(out).rstrip()


def make_sid(seed, n):
    f = H(seed, n, "sf", 4)
    if f == 0:
        return f"{10000 + H(seed, n, 's1', 80000)}-{pick(seed, n, 's2', 'ABCDEFGH')}"
    if f == 1:
        return f"{10 + H(seed, n, 's1', 89)}-{H(seed, n, 's2', 10000):04d}"
    if f == 2:
        return f"S{10000 + H(seed, n, 's1', 90000)}"
    return f"{100000 + H(seed, n, 's1', 900000)}"


def make_case(seed, n, state):
    review = D(2025, 9, 22) + TD(H(seed, n, "rv", 230))
    sid = make_sid(seed, n)
    days = pick(seed, n, "fd", [10, 14, 15, 21, 30, 30, 45, 60])
    clean = (n + seed) % 5 == 2
    k = 5 + H(seed, n, "ni", 4)
    if clean:
        off = H(seed, n, "co", 4)
        kinds = [CLEAN[(off + i) % 4] for i in range(k)]
    else:
        kinds = [KINDS[(state["k"] + i) % len(KINDS)] for i in range(k)]
        state["k"] += k
        rot = H(seed, n, "rot", k)
        kinds = kinds[rot:] + kinds[:rot]
    used = set()
    ext = []
    for j, (kind, pt) in enumerate(kinds):
        f = pick_field(pt, used, seed, n, f"pf{j}")
        used.add(f["name"])
        ext.append(build_item(kind, f, review, seed, n, j))
    nreq = 2 + H(seed, n, "nr", 2)
    rn = 1 + H(seed, n, "rn", 30)
    rext = []
    for j in range(nreq):
        requester, consent = COMBOS[state["q"] % len(COMBOS)]
        state["q"] += 1
        rext.append(build_request(seed, n, j, rn, requester, consent))
        rn += 1 + H(seed, n, f"rs{j}", 3)
    window = pick(seed, n, "wd", WINDOWS).format(d=days)
    c = {
        "seed": seed, "n": n, "sid": sid, "rd": review.isoformat(), "days": days,
        "ext": ext, "rext": rext, "window": window,
        "school": pick(seed, n, "sc", SCHOOLS), "grade": 1 + H(seed, n, "gr", 6),
        "teacher": pick(seed, n, "te", TEACHERS), "abs": 1 + H(seed, n, "ab", 14),
    }
    lay = (n + seed) % 3
    if lay == 0:
        text = layout_a(c)
    elif lay == 1:
        text = layout_b(c)
    else:
        text = layout_c(c)
    facts = {
        "student_id": sid,
        "review_date": c["rd"],
        "follow_up_days": days,
        "items": [e[0] for e in ext],
        "requests": [r[0] for r in rext],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    state = {"k": a.seed * 5, "q": a.seed * 3}
    for n in range(a.per_task):
        text, facts = make_case(a.seed, n, state)
        row = {"id": f"d-s{a.seed}-t685-{n:02d}", "sample_no": 685, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
