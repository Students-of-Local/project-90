import argparse
import hashlib
import json

WINGS = ["women", "men", "inclusive"]

WING_ROOM = {
    "women": ["Women's wing", "women only", "W wing"],
    "men": ["Men's wing", "men only", "M wing"],
    "inclusive": ["all-gender", "gender-inclusive", "inclusive wing"],
}
ACC_ROOM = {
    "yes": ["accessible", "ADA", "step-free", "roll-in shower"],
    "no": ["not accessible", "non-ADA", "no"],
}
FLOOR_ROOM = {
    "quiet": ["quiet floor", "quiet hours", "quiet"],
    "standard": ["standard floor", "regular", "general"],
}
WING_ST = {
    "women": ["women's wing requested", "women's housing", "W"],
    "men": ["men's wing requested", "men's housing", "M"],
    "inclusive": ["all-gender housing", "gender-inclusive housing", "inclusive"],
}
NEED_ST = {
    "yes": ["needs accessible room", "accessibility accommodation approved", "ADA room required"],
    "no": ["no accommodation", "no accessibility need", "none"],
}
QUIET_ST = {
    "quiet": ["prefers quiet floor", "quiet floor requested", "quiet"],
    "any": ["no floor preference", "any floor", "no preference"],
}

FIRST = ["Priya", "Tom", "Ana", "Mei Lin", "Jo", "Harbor", "Luis", "Amara", "Dev", "Sofia",
         "Kenji", "Fatima", "Noah", "Imani", "Carlos", "Linh", "Omar", "Greta", "Tariq", "Yuki",
         "Elena", "Marcus", "Zainab", "Pedro", "Hana", "Callum", "Nia", "Rohan", "Beatriz", "Sione"]
LAST = ["Nair", "Okafor", "Soto", "Zhou", "Park", "Quinn", "Ortega", "Haddad", "Kowalski", "Mbeki",
        "Tanaka", "Lindqvist", "Rahman", "Dubois", "Castillo", "Nguyen", "O'Brien", "Silva", "Adeyemi",
        "Fernandes", "Petrov", "Yilmaz", "Banerjee", "Kamau", "Moreau", "Alvarez", "Whitfield", "Ito",
        "Cohen", "Varga"]
HALLS = ["Harlow Hall", "Westmoor Hall", "Birchwood House", "Calder Hall", "Fennick Tower",
         "Ashby Hall", "Linden Court", "Marrow House"]
ORD = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth"]
NOTES = [
    "Move-in check-in opens Aug 24; keys at the front desk until 5 pm.",
    "Please confirm placements with the hall director before posting.",
    "Prepared by the Residence Life office.",
    "Roommate agreements are due in the second week of term.",
]
REQUESTS = [
    "Please assign each student a room and flag anyone who has to go on the waitlist.",
    "Can you place everyone and tell me who is waitlisted?",
    "",
]


class Rng:
    def __init__(self, seed, n):
        self.key = "%s-%s" % (seed, n)
        self.i = 0

    def u(self, m):
        h = hashlib.sha256(("%s-%d" % (self.key, self.i)).encode()).digest()
        self.i += 1
        return int.from_bytes(h[:8], "big") % m

    def pick(self, xs):
        return xs[self.u(len(xs))]

    def chance(self, p):
        return self.u(100) < p

    def shuffle(self, xs):
        xs = list(xs)
        for i in range(len(xs) - 1, 0, -1):
            j = self.u(i + 1)
            xs[i], xs[j] = xs[j], xs[i]
        return xs


def make_name(r):
    f = r.pick(FIRST)
    l = r.pick(LAST)
    t = r.u(100)
    if t < 12:
        l = r.pick(["Smith-Reyes", "Lopez-Ward", "Ng-Baker", "Okoye-Hall", "Tran-Moss"])
    elif t < 22:
        f = f + " " + r.pick(list("ABCDEFGHJKLMNPRST")) + "."
    elif t < 30:
        l = r.pick(["de la Cruz", "van Berg", "al-Sayed", "Mac Neil"])
    return f + " " + l


def make_names(r, n):
    names = []
    while len(names) < n:
        nm = make_name(r)
        low = nm.lower()
        ok = True
        for o in names:
            ol = o.lower()
            if low in ol or ol in low:
                ok = False
        if ok:
            names.append(nm)
    return names


def ensure_wing(rooms, w):
    if not any(x["wing"] == w for x in rooms):
        rooms[0]["wing"] = w


def gen(r, idx):
    nr = 4 + r.u(5)
    base = r.shuffle(WINGS)
    wl = [base[0], base[1], base[2] if r.chance(70) else base[0]]
    while len(wl) < nr:
        wl.append(r.pick(["women", "men", "men", "women", "inclusive"]))
    wl = r.shuffle(wl)
    used = set()
    rooms = []
    full_p = r.pick([10, 25, 40])
    for w in wl:
        while True:
            n = (1 + r.u(4)) * 100 + 1 + r.u(30)
            if n not in used:
                used.add(n)
                break
        beds = r.pick([1, 2, 2, 2, 3, 4])
        occ = beds if r.chance(full_p) else r.u(beds)
        rooms.append({
            "room_number": n,
            "wing": w,
            "beds": beds,
            "occupied": occ,
            "accessible": "yes" if r.chance(25) else "no",
            "floor": "quiet" if r.chance(40) else "standard",
        })
    if r.chance(60):
        rooms.sort(key=lambda x: x["room_number"])

    ns = 3 + r.u(6)
    names = make_names(r, ns)
    rw = [x["wing"] for x in rooms]
    students = []
    for i in range(ns):
        w = r.pick(rw) if r.chance(85) else r.pick(WINGS)
        students.append({
            "name": names[i],
            "wing": w,
            "accessible_need": "yes" if r.chance(25) else "no",
            "quiet_pref": "quiet" if r.chance(45) else "any",
        })

    edge = idx % 5
    if edge == 0:
        k = r.u(ns)
        s = students[k]
        s["accessible_need"] = "yes"
        ensure_wing(rooms, s["wing"])
        wr = [x for x in rooms if x["wing"] == s["wing"]]
        for x in wr:
            x["accessible"] = "no"
        wr[0]["accessible"] = "yes"
        wr[0]["occupied"] = wr[0]["beds"] if r.chance(50) else wr[0]["beds"] - 1
        if r.chance(50):
            o = students[(k + 1) % ns]
            o["wing"] = s["wing"]
            o["accessible_need"] = "yes"
    elif edge == 1:
        w = students[0]["wing"]
        ensure_wing(rooms, w)
        students[1]["wing"] = w
        wr = [x for x in rooms if x["wing"] == w]
        for x in wr:
            x["occupied"] = x["beds"]
        wr[0]["occupied"] = wr[0]["beds"] - 1
    elif edge == 2:
        s = students[1]
        w = s["wing"]
        ensure_wing(rooms, w)
        s["quiet_pref"] = "quiet"
        wr = [x for x in rooms if x["wing"] == w]
        for x in wr:
            x["floor"] = "standard"
        wr[0]["floor"] = "quiet"
        wr[0]["occupied"] = wr[0]["beds"]
    elif edge == 3:
        for x in rooms:
            if r.chance(60):
                x["occupied"] = 0
    return rooms, students


def bw(n):
    return "bed" if n == 1 else "beds"


def st_wing(r, w, allow_short):
    opts = WING_ST[w]
    if not allow_short:
        opts = [o for o in opts if len(o) > 1]
    return r.pick(opts)


def money(r, comma):
    v = 3600 + 25 * r.u(110)
    return "$" + (format(v, ",") if comma else str(v))


def closing(r):
    t = r.pick(REQUESTS)
    return t


# ---------------- layouts ----------------

def table_doc(r, hall, rooms, students):
    sep = r.pick([" | ", "\t"])
    show_rate = r.chance(60)
    comma_rate = r.chance(50)
    H = {
        "room": r.pick(["Room", "Rm", "Room no."]),
        "wing": r.pick(["Wing", "Section"]),
        "beds": r.pick(["Beds", "Capacity", "Total beds"]),
        "occ": r.pick(["Filled", "Occupied", "Occ", "Residents"]),
        "acc": r.pick(["Access", "Accessibility", "ADA status"]),
        "floor": r.pick(["Floor", "Floor type"]),
        "rate": "Rate",
    }
    keys = ["wing", "beds", "occ", "acc", "floor"]
    if show_rate:
        keys.append("rate")
    keys = r.shuffle(keys)
    if r.chance(75):
        keys = ["room"] + keys
    else:
        keys.insert(r.u(len(keys) + 1), "room")
    lines = [sep.join(H[k] for k in keys)]
    for rm in rooms:
        cell = {
            "room": str(rm["room_number"]),
            "wing": r.pick(WING_ROOM[rm["wing"]]),
            "beds": str(rm["beds"]),
            "occ": str(rm["occupied"]),
            "acc": r.pick(ACC_ROOM[rm["accessible"]]),
            "floor": r.pick(FLOOR_ROOM[rm["floor"]]),
            "rate": money(r, comma_rate) if show_rate else "",
        }
        lines.append(sep.join(cell[k] for k in keys))
    rooms_txt = "\n".join(lines)

    SH = {
        "name": r.pick(["Student", "Name"]),
        "wing": r.pick(["Wing requested", "Housing"]),
        "need": r.pick(["Accessibility", "Accommodation"]),
        "quiet": r.pick(["Floor pref", "Floor preference"]),
        "sid": "Student ID",
    }
    skeys = ["name", "wing", "need", "quiet"]
    if r.chance(40):
        skeys.append("sid")
    skeys = r.shuffle(skeys)
    pri = r.pick(["#", "Priority", "Rank"])
    sl = [sep.join([pri] + [SH[k] for k in skeys])]
    for i, s in enumerate(students):
        cell = {
            "name": s["name"],
            "wing": st_wing(r, s["wing"], True),
            "need": r.pick(NEED_ST[s["accessible_need"]]),
            "quiet": r.pick(QUIET_ST[s["quiet_pref"]]),
            "sid": str(100000 + r.u(899999)),
        }
        sl.append(sep.join([str(i + 1)] + [cell[k] for k in skeys]))
    st_txt = "\n".join(sl)

    intro = r.pick([
        "%s: room register for fall placement" % hall,
        "Room register - %s" % hall,
        "%s housing office export" % hall,
    ])
    mid = r.pick([
        "Waiting list, priority order (top row is served first)",
        "Students waiting for housing - priority order as listed",
        "Placement queue, highest priority first",
    ])
    out = intro + "\n" + rooms_txt + "\n\n" + mid + "\n" + st_txt + "\n\n" + r.pick(NOTES)
    c = closing(r)
    if c:
        out += " " + c
    return out


def prose_room(r, rm):
    b = "bed" if rm["beds"] == 1 else "beds"
    w = r.pick(WING_ROOM[rm["wing"]])
    a = r.pick(ACC_ROOM[rm["accessible"]])
    f = r.pick(FLOOR_ROOM[rm["floor"]])
    occw = r.pick(["filled", "occupied", "taken"])
    n = rm["room_number"]
    t = r.u(3)
    if t == 0:
        return "Room %d is listed as %s, with %d %s total and %d %s; access: %s; floor type: %s." % (
            n, w, rm["beds"], b, rm["occupied"], occw, a, f)
    if t == 1:
        return "Room %d (%s) has %d of its %d %s %s. Access: %s. Floor: %s." % (
            n, w, rm["occupied"], rm["beds"], b, occw, a, f)
    return "Room %d, %s: capacity %d, residents now %d; access: %s; floor: %s." % (
        n, w, rm["beds"], rm["occupied"], a, f)


def prose_student(r, i, s):
    w = st_wing(r, s["wing"], False)
    need = r.pick(NEED_ST[s["accessible_need"]])
    q = r.pick(QUIET_ST[s["quiet_pref"]])
    if r.u(2) == 0:
        return "%s is %s in the queue: %s; accommodation: %s; floor: %s." % (s["name"], ORD[i], w, need, q)
    return "%s, %s on the list. Wing: %s. Accommodation: %s. Floor: %s." % (s["name"], ORD[i], w, need, q)


def prose_doc(r, hall, rooms, students):
    rsent = " ".join(prose_room(r, rm) for rm in rooms)
    ssent = " ".join(prose_student(r, i, s) for i, s in enumerate(students))
    if r.chance(50):
        out = ssent + "\n\n" + "For these students, %s has the following rooms (current count). " % hall + rsent
    else:
        out = ("Housing check for %s. " % hall) + rsent + "\n\n" + \
            "Students waiting for a room, in priority order. " + ssent
    c = closing(r)
    if c:
        out += "\n\n" + c
    return out


def packet_doc(r, hall, rooms, students):
    sepr = r.pick([" - ", " | ", "; "])
    label = r.pick(["Room", "Rm"])
    rl = []
    for rm in rooms:
        b = bw(rm["beds"])
        v = r.u(3)
        if v == 0:
            bp = "%d %s, %d filled" % (rm["beds"], b, rm["occupied"])
        elif v == 1:
            bp = "capacity %d, occupied %d" % (rm["beds"], rm["occupied"])
        else:
            bp = "%d of %d %s taken" % (rm["occupied"], rm["beds"], b)
        parts = [
            r.pick(WING_ROOM[rm["wing"]]),
            bp,
            "access: " + r.pick(ACC_ROOM[rm["accessible"]]),
            "floor: " + r.pick(FLOOR_ROOM[rm["floor"]]),
        ]
        parts = r.shuffle(parts)
        rl.append("%s %d: %s" % (label, rm["room_number"], sepr.join(parts)))
    d_rooms = ("Facilities room inventory (housing office)", "\n".join(rl))

    split = r.chance(50)
    ql = []
    for i, s in enumerate(students):
        parts = [st_wing(r, s["wing"], False), "floor: " + r.pick(QUIET_ST[s["quiet_pref"]])]
        if not split:
            parts.append("accommodation: " + r.pick(NEED_ST[s["accessible_need"]]))
        parts = r.shuffle(parts)
        ql.append("%d. %s%s%s" % (i + 1, s["name"], sepr, sepr.join(parts)))
    d_queue = ("Application queue, priority order", "\n".join(ql))

    docs = [d_rooms, d_queue]
    if split:
        ml = ["%s: %s" % (s["name"], r.pick(NEED_ST[s["accessible_need"]])) for s in students]
        ml = r.shuffle(ml)
        docs.append(("Accessibility services memo (accommodation decisions on file)", "\n".join(ml)))
    if r.chance(60):
        docs.append(("Front desk note", r.pick(NOTES)))
    if r.chance(50):
        docs = r.shuffle(docs)
    out = "Placement packet: %s\n" % hall
    for k, (title, body) in enumerate(docs):
        out += "\n[%d] %s\n%s\n" % (k + 1, title, body)
    c = closing(r)
    if c:
        out += "\n" + c
    return out.rstrip("\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for idx in range(a.per_task):
        r = Rng(a.seed, idx)
        rooms, students = gen(r, idx)
        hall = r.pick(HALLS)
        layout = (idx + a.seed) % 3
        if layout == 0:
            text = table_doc(r, hall, rooms, students)
        elif layout == 1:
            text = prose_doc(r, hall, rooms, students)
        else:
            text = packet_doc(r, hall, rooms, students)
        key = " ".join(text.lower().split())
        if key in seen:
            text = text + "\nCase ref %d." % (idx + 1)
        seen.add(key)
        row = {
            "id": "d-s%d-t944-%02d" % (a.seed, idx),
            "sample_no": 944,
            "input": text,
            "facts": {"rooms": rooms, "students": students},
        }
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
