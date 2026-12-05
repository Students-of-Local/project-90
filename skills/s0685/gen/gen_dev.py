import argparse
import hashlib
import json

MON = ["Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun"]
MONUM = [9, 10, 11, 12, 1, 2, 3, 4, 5, 6]
SCHOOLS = ["Maple Grove Elementary", "Riverbend Elementary", "Cedar Hollow Elementary", "Larkspur Elementary",
           "Willow Creek Elementary", "Northfield Primary School", "Briar Hill Elementary", "Sunnyvale Heights Elementary"]
TEACHERS = ["Ms. Alvarez", "Mr. Okafor", "Mrs. Lindqvist", "Mr. Tanaka", "Ms. Brennan", "Mrs. Haddad",
            "Mr. Petrov", "Ms. Whitfield", "Mr. Delgado", "Ms. Nakamura"]
SUBJ = ["Reading", "Math", "Science", "Social Studies", "Writing", "Art", "Music", "PE", "Spelling", "Phonics"]
LETTERS = ["A", "A-", "B+", "B", "B-", "C+", "C", "D"]
FIELDS = ["Enrollment date", "Guardian contact", "Attendance total", "Grade entry", "Policy sign-off"]
CUES = {
    "active": ["currently enrolled", "active"],
    "transferred": ["transferred out", "transfer"],
    "withdrawn": ["withdrawn", "withdrawal"],
}
POLICIES = [
    "District Records Policy 5.12: every student file must contain the enrollment date, a guardian contact, an attendance total equal to the sum of the daily entries, dated grade entries with valid values, and a signed policy acknowledgment.",
    "Admin. Reg. 4-210 requires five items in each cumulative file: enrollment date, guardian contact, attendance total (must match the daily register), grade entries (value and date required), and policy sign-off.",
    "State education code excerpt: schools shall maintain accurate and complete pupil records. The attendance total shall be the sum of daily entries; each grade entry needs a valid mark and a date; guardians must be reachable; a signed acknowledgment of district policy is required.",
]
NOTES = [
    "Reading intervention group started in October.",
    "Library card issued.",
    "Allergy form returned by the family.",
    "Bus route changed after the winter break.",
    "Conference held with the guardian in November.",
    "Vision screening completed.",
    "Student helps with the class garden project.",
    "Lunch account balance reminder sent home.",
]


class R:
    def __init__(self, seed, n):
        self.base = "%s-%s" % (seed, n)
        self.k = 0

    def int(self, m):
        self.k += 1
        h = hashlib.sha256(("%s-%d" % (self.base, self.k)).encode()).digest()
        return int.from_bytes(h[:8], "big") % m

    def ch(self, seq):
        return seq[self.int(len(seq))]

    def shuffle(self, seq):
        a = list(seq)
        for i in range(len(a) - 1, 0, -1):
            j = self.int(i + 1)
            a[i], a[j] = a[j], a[i]
        return a


def dfmt(style, y, mi, d):
    mo = MONUM[mi]
    yy = y if mi < 4 else y + 1
    if style == 0:
        return "%d-%02d-%02d" % (yy, mo, d)
    if style == 1:
        return "%02d/%02d/%d" % (mo, d, yy)
    return "%d %s %d" % (d, MON[mi], yy)


def cap(s):
    return s[0].upper() + s[1:]


def lay_a(c, r):
    top = ["%s | Cumulative record audit | SY %s" % (c["school"], c["sy"]),
           "%s | Grade %d | Room %d | Teacher %s" % (c["sid"], c["g"], c["room"], c["teacher"])]
    if r.int(2):
        top.reverse()
    if c["pop_on"]:
        top.append("School population: %s" % c["pop"])
    st = ["%s: %s" % (cap(c["LS"]), c["cue"])]
    if c["sv"] != "active":
        st.append("Exit date: %s" % c["exit"])
    ck = ["Intake checklist | On file"] + ["%s | %s" % (nm, "yes" if p else "no") for nm, p in c["fields"]]
    ck.append("%s: %d of 5" % (cap(c["LK"]), c["K"]))
    at = ["Month | Days present"] + ["%s | %d" % (m, v) for m, v in zip(MON, c["vals"])]
    pair = ["%s: %d" % (cap(c["LC"]), c["computed"]), "%s: %d" % (cap(c["LR"]), c["recorded"])]
    if r.int(2):
        pair.reverse()
    at += pair
    gr = ["No. | Subject | Date | Mark"]
    for i, (s, d, mk) in enumerate(c["entries"]):
        gr.append("%d | %s | %s | %s" % (i + 1, s, d, mk))
    gr.append("%s: %d" % (cap(c["LV"]), c["V"]))
    po = ["Policy excerpt: " + c["policy"]]
    nt = ["Notes: " + " ".join(c["notes"])]
    blocks = r.shuffle([st, ck, at, gr, po, nt])
    return "\n".join(top) + "\n\n" + "\n\n".join("\n".join(b) for b in blocks)


def lay_b(c, r):
    k = r.int(3)
    if k == 0:
        intro = "%s is a Grade %d student in Room %d at %s, where %s keeps the cumulative file." % (
            c["sid"], c["g"], c["room"], c["school"], c["teacher"])
    elif k == 1:
        intro = "%s keeps the cumulative file for the Grade %d student filed under %s at %s (Room %d)." % (
            c["teacher"], c["g"], c["sid"], c["school"], c["room"])
    else:
        intro = "Audit of the cumulative file at %s, Room %d: the student is %s, Grade %d, teacher %s." % (
            c["school"], c["room"], c["sid"], c["g"], c["teacher"])
    if c["pop_on"]:
        intro += " The school has a population of %s." % c["pop"]
    p_st = "The %s shows %s" % (c["LS"], c["cue"])
    if c["sv"] != "active":
        p_st += ", with an exit date of %s" % c["exit"]
    p_st += "."
    on = ", ".join(nm.lower() for nm, p in c["fields"] if p) or "none"
    off = ", ".join(nm.lower() for nm, p in c["fields"] if not p) or "none"
    p_ck = "Items on file: %s; items not on file: %s. Intake checklist, %s: %d of 5." % (on, off, c["LK"], c["K"])
    months = ", ".join("%s %d" % (m, v) for m, v in zip(MON, c["vals"]))
    p_at = "Days present by month: %s. Adding up the daily entries, the %s is %d; the %s is %d." % (
        months, c["LC"], c["computed"], c["LR"], c["recorded"])
    ents = "; ".join("%s %s %s" % e for e in c["entries"])
    p_gr = "Gradebook export lines: %s. Count of %s: %d." % (ents, c["LV"], c["V"])
    p_po = "Policy excerpt: " + c["policy"]
    p_nt = "Teacher notes: " + " ".join(c["notes"])
    rest = r.shuffle([p_st, p_ck, p_at, p_gr, p_po, p_nt])
    sep = "\n\n" if r.int(2) else " "
    return intro + sep + sep.join(rest)


def lay_c(c, r):
    reg = ["Registrar enrollment form", "Student ID: %s" % c["sid"], "School: %s" % c["school"],
           "Grade: %d   Room: %d   Homeroom teacher: %s" % (c["g"], c["room"], c["teacher"]),
           "%s: %s" % (cap(c["LS"]), c["cue"])]
    if c["sv"] != "active":
        reg.append("Exit date: %s" % c["exit"])
    if c["pop_on"]:
        reg.append("School population: %s" % c["pop"])
    chk = ["Records office checklist"] + ["- %s: %s" % (nm.lower(), "yes" if p else "no") for nm, p in c["fields"]]
    chk.append("%s: %d of 5" % (cap(c["LK"]), c["K"]))
    att = ["Attendance register extract"] + ["%s: %d days" % (m, v) for m, v in zip(MON, c["vals"])]
    pair = ["%s: %d" % (cap(c["LC"]), c["computed"]), "%s: %d" % (cap(c["LR"]), c["recorded"])]
    if r.int(2):
        pair.reverse()
    att += pair
    gr = ["Gradebook export (subject, date, mark)"] + ["%s, %s, %s" % e for e in c["entries"]]
    gr.append("%s: %d" % (cap(c["LV"]), c["V"]))
    pol = ["District policy excerpt", c["policy"]]
    nt = ["Teacher note", " ".join(c["notes"])]
    docs = r.shuffle([reg, chk, att, gr, pol, nt])
    out = []
    for i, d in enumerate(docs):
        out.append("=== Doc %d: %s ===\n%s" % (i + 1, d[0], "\n".join(d[1:])))
    pre = ""
    if r.int(2):
        pre = "%s records packet from %s\n\n" % (c["sid"], c["school"])
    return pre + "\n\n".join(out)


def gen(seed, n):
    r = R(seed, n)
    sid = r.ch(["STU-", "SID-", "PUP-", "S-"]) + str(1000 + r.int(8999))
    sv = ["active", "active", "transferred", "withdrawn"][(n + r.int(4)) % 4]
    cue = r.ch(CUES[sv])
    K = r.ch([5, 5, 5, 4, 4, 3, 2, 1, 0, 4, 3])
    names = r.shuffle(FIELDS)
    present = set(names[:K])
    fields = [(nm, nm in present) for nm in r.shuffle(FIELDS)]
    m = 3 + r.int(8)
    vals = [12 + r.int(8) for _ in range(m)]
    computed = sum(vals)
    if r.int(2):
        recorded = computed
    else:
        dlt = 1 + r.int(9)
        recorded = computed + (dlt if r.int(2) else -dlt)
        if recorded < 0:
            recorded = computed + dlt
    V = r.int(13)
    I = r.int(4)
    if V == 0 and I == 0:
        I = 1
    y0 = 2022 + r.int(3)
    ds = r.int(3)
    scheme = r.int(2)

    def mark():
        if scheme == 0:
            return r.ch(LETTERS)
        return str(55 + r.int(46))

    entries = []
    for _ in range(V):
        entries.append((r.ch(SUBJ), dfmt(ds, y0, r.int(m), 1 + r.int(28)), mark()))
    for _ in range(I):
        kind = r.int(3)
        s = r.ch(SUBJ)
        d = dfmt(ds, y0, r.int(m), 1 + r.int(28))
        if kind == 0:
            entries.append((s, "n/a", mark()))
        elif kind == 1:
            entries.append((s, d, "--"))
        else:
            entries.append((s, d, "ZZ"))
    entries = r.shuffle(entries)
    pop = 380 + r.int(1100)
    popstr = "{:,}".format(pop) if r.int(2) else str(pop)
    c = {
        "sid": sid, "sv": sv, "cue": cue, "K": K, "fields": fields, "vals": vals,
        "computed": computed, "recorded": recorded, "V": V, "entries": entries,
        "school": r.ch(SCHOOLS), "teacher": r.ch(TEACHERS), "g": 1 + r.int(6), "room": 100 + r.int(40),
        "sy": "%d-%s" % (y0, str(y0 + 1)[2:]),
        "exit": dfmt(ds, y0, m - 1, 1 + r.int(28)),
        "pop": popstr, "pop_on": r.int(2) == 1,
        "policy": r.ch(POLICIES),
        "notes": r.shuffle(NOTES)[:1 + r.int(2)],
        "LS": r.ch(["enrollment status", "status field", "enrollment standing"]),
        "LK": r.ch(["required fields present", "required items on file", "req. fields found"]),
        "LR": r.ch(["attendance total on record", "recorded YTD attendance", "ATT total as written"]),
        "LC": r.ch(["sum of daily entries", "recomputed total", "computed attendance"]),
        "LV": r.ch(["grade entries with a valid value and date", "valid grade entries", "gradebook lines passing the check"]),
    }
    lay = (n + seed) % 3
    text = [lay_a, lay_b, lay_c][lay](c, r)
    facts = {
        "student_id": sid,
        "enrollment_status": sv,
        "required_fields_present": K,
        "attendance_recorded_total": recorded,
        "attendance_computed_total": computed,
        "grade_entries_valid": V,
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        text, facts = gen(a.seed, i)
        row = {"id": "d-s%d-t685-%02d" % (a.seed, i), "sample_no": 685, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
