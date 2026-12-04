import argparse
import hashlib
import json
import sys

COURSES = [
    "COMM 210 Public Speaking", "COMM 101 Intro to Communication", "COMM 315 Media Writing",
    "COMM 240 Interpersonal Communication", "JOUR 220 News Reporting",
    "COMM 402 Persuasion and Rhetoric", "COMM 330 Organizational Communication",
    "COMM 285 Digital Storytelling", "COMM 360 Intercultural Communication",
]
TERMS = ["Fall 2025", "Spring 2026", "Summer 2025", "Winter 2026", "Fall 2024", "Spring 2025"]
SECS = ["", "", " Section 02", ", Sec. 003", " (Sec 01)", " - Section 4"]
FIRST = ["Maren", "Dee", "Tomas", "Priya", "Jon", "Ines", "Kofi", "Lena", "Omar", "Yuki", "Bram", "Sasha",
         "Nadia", "Ravi", "Elise", "Mateo", "Hana", "Cole", "Imani", "Teo", "Wren", "Luca", "Zara", "Pedro",
         "Aiko", "Noel", "Greta", "Idris", "Mina", "Felix"]
LAST = ["Quill", "Park", "Vega", "Shah", "Marlow", "Duarte", "Mensah", "Holt", "Haddad", "Tanaka", "Voss",
        "Ibarra", "Kowal", "Nair", "Fontaine", "Reyes", "Sato", "Whitlock", "Abara", "Lund", "Pryce", "Moretti",
        "Okoye", "Brandt", "Calloway", "Dunmore", "Ferrari", "Gill", "Hargrove", "Isaksen"]
SPECIAL = ["Mary-Kate O'Rourke", "Ana de la Cruz", "LeShawn Ortiz-Ray", "Tran Thi Mai", "Jo-Ann Pike",
           "Sam O'Neil", "Dee Nguyen-Hale", "Rafael da Silva", "Amy Lou Whitcomb", "Li Wen", "Kiri te Rangi",
           "Noor al-Sayed"]
INSTR = ["Okafor", "Lindqvist", "Ramaswamy", "Castellano", "Bergstrom", "Adeyemi"]
BOUNDARY = [90.0, 89.99, 80.0, 79.99, 70.0, 69.5, 60.0, 59.99, 100.0, 89.5, 92.5, 73.33, 0.0, 77.5]
HELDS = [14, 15, 16, 18, 20, 24, 28, 30, 36, 40, 42, 45]
YES_W = ["withdrew", "withdrawal", "dropped"]
NO_W = ["enrolled", "active"]
YES_P = ["the student withdrew", "a withdrawal is on file", "the student dropped the course"]
NO_P = ["the student is still enrolled", "the student remains active", "still enrolled at term end"]

LABELS = [
    dict(id="ID", nm="Name", held="Held", att="Present", exc="Excused", fin="Final %", st="Status"),
    dict(id="Student ID", nm="Student", held="Sessions held", att="Attended", exc="Excused abs.",
         fin="Final mark", st="Enrollment status"),
    dict(id="Stu ID", nm="Student name", held="Mtgs held", att="Pres", exc="Exc", fin="Course avg %",
         st="Record"),
    dict(id="ID no.", nm="Name", held="Classes held", att="Sessions attended", exc="Excused",
         fin="Final score", st="Status"),
]


class R:
    def __init__(self, seed, i):
        self.k = "%d-%d" % (seed, i)
        self.c = 0

    def int(self, m):
        self.c += 1
        h = hashlib.sha256(("%s-%d" % (self.k, self.c)).encode()).hexdigest()
        return int(h[:12], 16) % m

    def pick(self, l):
        return l[self.int(len(l))]

    def chance(self, p):
        return self.int(100) < p

    def shuffle(self, l):
        l = list(l)
        for j in range(len(l) - 1, 0, -1):
            k = self.int(j + 1)
            l[j], l[k] = l[k], l[j]
        return l


def head(r, course, sec, term):
    st = r.int(4)
    if st == 0:
        return "%s%s | %s | Roster and grade export" % (course, sec, term)
    if st == 1:
        return "%s - %s%s - attendance and gradebook register" % (term, course, sec)
    if st == 2:
        return "Term: %s\nCourse: %s%s\nInstructor of record: Prof. %s" % (term, course, sec, r.pick(INSTR))
    return "Class register for %s%s, %s." % (course, sec, term)


def make_students(r, n, forced):
    held_same = r.chance(65)
    base = r.pick(HELDS)
    names, ids, studs = set(), set(), []
    ws = [r.chance(28) for _ in range(n)]
    if forced and not any(ws):
        ws[r.int(n)] = True
    for j in range(n):
        while True:
            if r.chance(15):
                nm = r.pick(SPECIAL)
            else:
                nm = r.pick(FIRST) + " " + r.pick(LAST)
            if nm not in names:
                names.add(nm)
                break
        while True:
            sid = "S-%d" % (10000 + r.int(89999))
            if sid not in ids:
                ids.add(sid)
                break
        held = base if held_same else max(10, base - r.int(5))
        exc = r.pick([0, 0, 0, 1, 1, 2, 3])
        exc = min(exc, held - 1)
        avail = held - exc
        w = ws[j]
        mode = r.int(10)
        if w:
            att = int(avail * r.int(60) / 100)
        elif mode == 0:
            att = avail
        elif mode == 9:
            att = int(avail * r.int(30) / 100)
        else:
            missed = r.int(avail // 4 + 2)
            att = max(0, avail - missed)
        if r.chance(35):
            mark = r.pick(BOUNDARY)
        else:
            mark = round((4000 + r.int(6000)) / 100.0, 2)
        studs.append(dict(student_id=sid, name=nm, sessions_held=held, sessions_attended=att,
                          sessions_excused=exc, final_mark=float(mark),
                          withdrew="yes" if w else "no"))
    return studs, held_same


def word(r, s):
    return r.pick(YES_W) if s["withdrew"] == "yes" else r.pick(NO_W)


def phrase(r, s):
    return r.pick(YES_P) if s["withdrew"] == "yes" else r.pick(NO_P)


def layout_table(r, course, sec, term, studs, L):
    lines = [head(r, course, sec, term)]
    if r.chance(50):
        lines.append("Meets Tue/Thu 9:30-10:45, Room %d" % (100 + r.int(300)))
    lines.append("")
    cols = ["id", "nm", "held", "att", "exc", "fin", "st"]
    if r.chance(60):
        cols.append("cr")
    if r.chance(50):
        cols.append("lv")
    cols = r.shuffle(cols)
    if r.chance(50):
        cols.remove("id")
        cols.insert(0, "id")
    lab = dict(L)
    lab["cr"] = "Credits"
    lab["lv"] = "Level"
    lines.append(" | ".join(lab[c] for c in cols))
    for s in studs:
        cell = dict(id=s["student_id"], nm=s["name"], held=str(s["sessions_held"]),
                    att=str(s["sessions_attended"]), exc=str(s["sessions_excused"]),
                    fin=repr(s["final_mark"]), st=word(r, s), cr=str(r.pick([3, 3, 4])),
                    lv=r.pick(["Fr", "So", "Jr", "Sr"]))
        lines.append(" | ".join(cell[c] for c in cols))
    f = r.int(3)
    if f == 0:
        lines.append("")
        lines.append("Roster count: %d" % len(studs))
    elif f == 1:
        lines.append("")
        lines.append("Records due to the registrar within 7 days of grade posting.")
    return "\n".join(lines)


def layout_prose(r, course, sec, term, studs, L):
    style = r.int(3)
    sents = []
    tmpl = r.int(3)
    for s in studs:
        h, a, e, f = s["sessions_held"], s["sessions_attended"], s["sessions_excused"], repr(s["final_mark"])
        sp = phrase(r, s)
        t = tmpl if r.chance(60) else r.int(3)
        if t == 0:
            x = "%s (%s) attended %d of %d sessions held and had %d excused, finishing with a final mark of %s; %s." % (
                s["name"], s["student_id"], a, h, e, f, sp)
        elif t == 1:
            x = "Student %s, %s: sessions held %d, present %d, excused %d, final %s; %s." % (
                s["student_id"], s["name"], h, a, e, f, sp)
        else:
            x = "%s (%s) was present %d times out of %d meetings, with %d excused absences, and a final percentage of %s; %s." % (
                s["name"], s["student_id"], a, h, e, f, sp)
        sents.append(x)
    body = "\n".join(sents)
    if style == 0:
        return head(r, course, sec, term) + "\n\nNotes from the instructor's gradebook for the 4 o'clock cohort:\n" + body
    if style == 1:
        return head(r, course, sec, term) + "\n\n" + body + "\n\nPlease keep these on file for the term audit."
    return body + "\n\nThese entries belong to %s%s, %s. Room %d, meets twice weekly." % (
        course, sec, term, 100 + r.int(300))


def layout_packet(r, course, sec, term, studs, L, held_same):
    docs = []
    d1 = ["ATTENDANCE ROLL", head(r, course, sec, term)]
    if held_same:
        d1.append("Class sessions held this term: %d" % studs[0]["sessions_held"])
    for s in studs:
        parts = []
        if not held_same:
            parts.append("%s %d" % (L["held"].lower(), s["sessions_held"]))
        parts.append("%s %d" % (L["att"].lower(), s["sessions_attended"]))
        parts.append("%s %d" % (L["exc"].lower(), s["sessions_excused"]))
        d1.append("%s %s - %s" % (s["student_id"], s["name"], ", ".join(parts)))
    docs.append("\n".join(d1))
    with_names = r.chance(50)
    d2 = ["GRADEBOOK EXPORT (posted 12/%02d)" % (10 + r.int(15))]
    for s in studs:
        if with_names:
            d2.append("%s | %s | %s %s" % (s["student_id"], s["name"], L["fin"].lower(), repr(s["final_mark"])))
        else:
            d2.append("%s | %s %s" % (s["student_id"], L["fin"].lower(), repr(s["final_mark"])))
    d3 = ["ENROLLMENT OFFICE NOTE"]
    for s in studs:
        if r.chance(50):
            d3.append("%s (%s): %s %s" % (s["student_id"], s["name"], L["st"].lower(), word(r, s)))
        else:
            d3.append("%s: %s" % (s["student_id"], word(r, s)))
    rest = ["\n".join(d2), "\n".join(d3)]
    if r.chance(50):
        rest.reverse()
    docs.extend(rest)
    if r.chance(50):
        docs.append("Memo from the registrar: term records are due 14 days after the final exam.")
    return "\n\n---\n\n".join(docs)


def build(seed, i):
    r = R(seed, i)
    course = r.pick(COURSES)
    sec = r.pick(SECS)
    term = r.pick(TERMS)
    n = 3 + r.int(5)
    forced = (seed * 10 + i) % 4 == 1
    studs, held_same = make_students(r, n, forced)
    L = LABELS[r.int(4)]
    lay = (i + seed) % 3
    if lay == 0:
        text = layout_table(r, course, sec, term, studs, L)
    elif lay == 1:
        text = layout_prose(r, course, sec, term, studs, L)
    else:
        text = layout_packet(r, course, sec, term, studs, L, held_same)
    facts = dict(course=course, term=term, students=studs)
    return {"id": "d-s%d-t668-%02d" % (seed, i), "sample_no": 668, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        row = build(a.seed, i)
        key = " ".join(row["input"].lower().split())
        k = 0
        while key in seen:
            k += 1
            row = build(a.seed, i + 1000 * k)
            row["id"] = "d-s%d-t668-%02d" % (a.seed, i)
            key = " ".join(row["input"].lower().split())
        seen.add(key)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
