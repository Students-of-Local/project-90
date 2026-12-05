import argparse
import hashlib
import json
import sys


def digest(seed, *parts):
    s = seed + "\x1f" + "\x1f".join(str(p) for p in parts)
    return hashlib.sha256(s.encode("utf-8")).digest()


def rint(seed, *parts, lo, hi):
    d = digest(seed, *parts)
    return lo + int.from_bytes(d[:8], "big") % (hi - lo + 1)


def choose(seq, seed, *parts):
    d = digest(seed, *parts)
    return seq[int.from_bytes(d[:8], "big") % len(seq)]


FIRST = ["Mei", "Tom", "Ana", "Priya", "Luis", "Harbor", "Jo", "Sam",
         "Noor", "Elif", "Kai", "Rosa", "Dmitri", "Yara", "Owen", "Zoe",
         "Malik", "Suki", "Ravi", "Lena", "Cato", "Ines", "Bram", "Talia"]
LAST = ["Zhou", "Okafor", "Soto", "Nair", "Ortega", "Quinn", "Park", "Lin",
        "Haddad", "Demir", "Fen", "Vega", "Volkov", "Saleh", "Pryce",
        "Adler", "Reyes", "Tan", "Menon", "Falk", "Ames", "Duarte",
        "Voss", "Kerr"]

ROOM_WING = {
    "women": ["Women's wing", "women only", "W wing"],
    "men": ["Men's wing", "men only", "M wing"],
    "inclusive": ["all-gender", "gender-inclusive", "inclusive wing"],
}
ROOM_ACC = {
    "yes": ["accessible", "ADA", "step-free", "roll-in shower"],
    "no": ["not accessible", "non-ADA", "no"],
}
FLOOR = {
    "quiet": ["quiet floor", "quiet hours", "quiet"],
    "standard": ["standard floor", "regular", "general"],
}
STU_WING = {
    "women": ["women's wing requested", "women's housing", "W"],
    "men": ["men's wing requested", "men's housing", "M"],
    "inclusive": ["all-gender housing", "gender-inclusive housing", "inclusive"],
}
STU_ACC = {
    "yes": ["needs accessible room", "accessibility accommodation approved", "ADA room required"],
    "no": ["no accommodation", "no accessibility need", "none"],
}
QUIET = {
    "quiet": ["prefers quiet floor", "quiet floor requested", "quiet"],
    "any": ["no floor preference", "any floor", "no preference"],
}

WINGS = ["women", "men", "inclusive"]


def make_names(seed, n, count):
    used = set()
    names = []
    i = 0
    while len(names) < count:
        d = digest(seed, n, "name", i)
        f = FIRST[int.from_bytes(d[0:4], "big") % len(FIRST)]
        l = LAST[int.from_bytes(d[4:8], "big") % len(LAST)]
        nm = f + " " + l
        if nm not in used:
            used.add(nm)
            names.append(nm)
        i += 1
    return names


def make_room_numbers(seed, n, count):
    used = set()
    nums = []
    i = 0
    while len(nums) < count:
        num = rint(seed, n, "rn", i, lo=100, hi=520)
        if num not in used:
            used.add(num)
            nums.append(num)
        i += 1
    return nums


def build_case(seed, n):
    n_rooms = rint(seed, n, "nrooms", lo=3, hi=6)
    n_students = rint(seed, n, "nst", lo=2, hi=5)
    rnums = make_room_numbers(seed, n, n_rooms)
    rooms = []
    for r in range(n_rooms):
        wing = WINGS[n % 3] if r == 0 else choose(WINGS, seed, n, "rwing", r)
        beds = rint(seed, n, "beds", r, lo=1, hi=4)
        occ = rint(seed, n, "occ", r, lo=0, hi=beds)
        if r == 0:
            acc = "yes" if n % 2 == 0 else "no"
        else:
            acc = choose(["yes", "no"], seed, n, "racc", r)
        if r == 0:
            floor = "quiet" if (n // 2) % 2 == 0 else "standard"
        else:
            floor = choose(["quiet", "standard"], seed, n, "rfloor", r)
        rooms.append({"room_number": rnums[r], "wing": wing, "beds": beds,
                      "occupied": occ, "accessible": acc, "floor": floor})
    names = make_names(seed, n, n_students)
    students = []
    for s in range(n_students):
        wing = WINGS[n % 3] if s == 0 else choose(WINGS, seed, n, "swing", s)
        if s == 0:
            accn = "yes" if n % 2 == 0 else "no"
        else:
            accn = choose(["yes", "no"], seed, n, "sacc", s)
        if s == 0:
            qp = "quiet" if (n // 2) % 2 == 0 else "any"
        else:
            qp = choose(["quiet", "any"], seed, n, "sqp", s)
        students.append({"name": names[s], "wing": wing,
                         "accessible_need": accn, "quiet_pref": qp})
    return rooms, students


def room_view(seed, n, r, room):
    return {
        "num": room["room_number"],
        "wing": choose(ROOM_WING[room["wing"]], seed, n, "rwc", r),
        "beds": room["beds"],
        "occ": room["occupied"],
        "acc": choose(ROOM_ACC[room["accessible"]], seed, n, "rac", r),
        "floor": choose(FLOOR[room["floor"]], seed, n, "rfc", r),
    }


def stu_view(seed, n, s, stu):
    return {
        "name": stu["name"],
        "wing": choose(STU_WING[stu["wing"]], seed, n, "swc", s),
        "acc": choose(STU_ACC[stu["accessible_need"]], seed, n, "sac", s),
        "quiet": choose(QUIET[stu["quiet_pref"]], seed, n, "sqc", s),
    }


def tpl_worksheet(rv, sv):
    lines = ["RESIDENCE HALL ASSIGNMENT WORKSHEET",
             "Residential Life office -- new-term placement", "",
             "ROOM INVENTORY"]
    for x in rv:
        lines.append("Room %d -- %s; %d beds; %d occupied; %s; %s." %
                     (x["num"], x["wing"], x["beds"], x["occ"], x["acc"], x["floor"]))
    lines.append("")
    lines.append("WAITLIST (priority order)")
    for i, x in enumerate(sv, 1):
        lines.append("%d. %s -- %s; %s; %s." %
                     (i, x["name"], x["wing"], x["acc"], x["quiet"]))
    return "\n".join(lines)


def tpl_email(rv, sv):
    lines = ["From: Assignments Desk <housing@reslife.example>",
             "Subject: Fall placement -- rooms on hand and pending requests",
             "", "Team, here is where things stand.", "", "Rooms on hand:"]
    for x in rv:
        lines.append("- %d: %s, %d beds, %d taken, %s, %s" %
                     (x["num"], x["wing"], x["beds"], x["occ"], x["acc"], x["floor"]))
    lines.append("")
    lines.append("Students still to place, in the order we must honor:")
    for x in sv:
        lines.append("* %s (%s, %s, %s)" %
                     (x["name"], x["wing"], x["acc"], x["quiet"]))
    return "\n".join(lines)


def tpl_register(rv, sv):
    lines = ["HOUSING REGISTER (raw export) + CODEBOOK", "",
             "ROOMS | wing | beds | taken | access | floor"]
    for x in rv:
        lines.append("%d | %s | %d | %d | %s | %s" %
                     (x["num"], x["wing"], x["beds"], x["occ"], x["acc"], x["floor"]))
    lines.append("")
    lines.append("STUDENTS | wing | accommodation | floor_pref")
    for x in sv:
        lines.append("%s | %s | %s | %s" %
                     (x["name"], x["wing"], x["acc"], x["quiet"]))
    lines.append("")
    lines.append("Codebook: wing in {women only, men only, all-gender}; "
                 "access in {ADA, non-ADA}; floor in {quiet floor, standard floor}; "
                 "accommodation in {accessibility accommodation approved, no accessibility need}; "
                 "floor_pref in {prefers quiet floor, no floor preference}.")
    return "\n".join(lines)


def tpl_workorder(rv, sv):
    lines = ["WORK ORDER PACKET -- Room Assignment Batch",
             "WO reference and current standing", "",
             "Rooms available this cycle:"]
    for x in rv:
        lines.append("  Room %d (%s): %d beds, %d filled, %s, %s." %
                     (x["num"], x["wing"], x["beds"], x["occ"], x["acc"], x["floor"]))
    lines.append("")
    lines.append("Placement queue (do not reorder):")
    for i, x in enumerate(sv, 1):
        lines.append("  %d) %s -- %s, %s, %s" %
                     (i, x["name"], x["wing"], x["acc"], x["quiet"]))
    return "\n".join(lines)


def tpl_schedule(rv, sv):
    lines = ["HOUSING SCHEDULE (cell dump)",
             "Room | Wing | Beds | Occupied | Access | Floor"]
    for x in rv:
        lines.append("%d | %s | %d | %d | %s | %s" %
                     (x["num"], x["wing"], x["beds"], x["occ"], x["acc"], x["floor"]))
    lines.append("")
    lines.append("Student | Wing | Accommodation | Floor")
    for x in sv:
        lines.append("%s | %s | %s | %s" %
                     (x["name"], x["wing"], x["acc"], x["quiet"]))
    return "\n".join(lines)


def tpl_memo(rv, sv):
    lines = ["MEMO to the assignments desk", "",
             "Current rooms in the hall:"]
    for x in rv:
        lines.append("Room %d is %s with %d beds and %d already filled; it is %s and sits on a %s." %
                     (x["num"], x["wing"], x["beds"], x["occ"], x["acc"], x["floor"]))
    lines.append("")
    lines.append("Students waiting, highest priority first:")
    for x in sv:
        lines.append("%s has %s, %s, and %s." %
                     (x["name"], x["wing"], x["acc"], x["quiet"]))
    return "\n".join(lines)


def tpl_portal(rv, sv):
    lines = ["RESIDENCE PORTAL EXPORT", "== Rooms =="]
    for x in rv:
        lines.append("[%d] %s | beds %d | taken %d | %s | %s" %
                     (x["num"], x["wing"], x["beds"], x["occ"], x["acc"], x["floor"]))
    lines.append("== Pending students (priority) ==")
    for i, x in enumerate(sv, 1):
        lines.append("%02d %s | %s | %s | %s" %
                     (i, x["name"], x["wing"], x["acc"], x["quiet"]))
    return "\n".join(lines)


TEMPLATES = [tpl_worksheet, tpl_email, tpl_register, tpl_workorder,
             tpl_schedule, tpl_memo, tpl_portal]


def make_row(seed, n):
    rooms, students = build_case(seed, n)
    rv = [room_view(seed, n, r, rooms[r]) for r in range(len(rooms))]
    sv = [stu_view(seed, n, s, students[s]) for s in range(len(students))]
    offset = rint(seed, "toff", lo=0, hi=len(TEMPLATES) - 1)
    text = TEMPLATES[(n + offset) % len(TEMPLATES)](rv, sv)
    facts = {"rooms": rooms, "students": students}
    idv = "v-s0944-%02d-%s" % (n, digest(seed, n, "id").hex()[:6])
    return {"id": idv, "sample_no": 944, "input": text, "facts": facts}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", required=True)
    p.add_argument("--per-task", type=int, required=True)
    a = p.parse_args()
    out = [json.dumps(make_row(a.seed, n)) for n in range(a.per_task)]
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
