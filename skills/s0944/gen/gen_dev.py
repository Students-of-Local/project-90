#!/usr/bin/env python3
# Dev case generator for family s0944: assign rooms to students.
import argparse
import hashlib
import json
import sys

FAMILY = "s0944"


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


FIRST = ["Maya", "Lena", "Tom", "Jon", "Ana", "Omar", "Eli", "Priya", "Zoe", "Sam",
         "Iris", "Noah", "Leo", "Mina", "Ravi", "Hana", "Ben", "Yara", "Caleb", "Dana"]
LAST = ["Ortiz", "Park", "Reyes", "Bell", "Cruz", "Haddad", "Novak", "Nair", "Hart",
        "Lowe", "Stone", "Kim", "Ferraro", "Osei", "Lindqvist", "Mendes", "Quinn", "Adler"]
WING_LABEL = {"female": ["Women's Wing", "Women's Floor"], "male": ["Men's Wing", "Men's Floor"]}
TYPE_LABEL = {"accessible": ["accessible", "ADA"], "standard": ["standard", "regular"]}
GENDER_LABEL = {"female": ["Female", "F"], "male": ["Male", "M"]}
ACC_LABEL = {"required": ["accessible room required", "accommodation approved"],
             "not_required": ["no accommodation", "none"]}


def make_case(seed, n):
    nrooms = 2 + h(seed, n, "nr") % 4
    rooms = []
    for i in range(nrooms):
        wing = ["female", "male"][h(seed, n, f"w{i}") % 2]
        rtype = ["standard", "accessible"][h(seed, n, f"t{i}") % 2]
        beds = 1 + h(seed, n, f"b{i}") % 4
        filled = h(seed, n, f"f{i}") % (beds + 1)
        if filled == beds and h(seed, n, f"g{i}") % 2:
            filled = max(0, beds - 1)
        label = f"{100 + 10 * (i + 1) + (h(seed, n, f'l{i}') % 9)}"
        if h(seed, n, f"x{i}") % 3 == 0:
            label = f"{chr(65 + i)}{1 + h(seed, n, f'y{i}') % 20:02d}"
        rooms.append({"room": label, "wing": wing, "room_type": rtype,
                      "beds": beds, "filled": filled})
    nstud = 2 + h(seed, n, "ns") % 5
    students = []
    used = set()
    for j in range(nstud):
        while True:
            name = f"{FIRST[h(seed, n, f'fn{j}') % len(FIRST)]} {LAST[h(seed, n, f'ln{j}') % len(LAST)]}"
            if name not in used:
                used.add(name)
                break
        gender = ["female", "male"][h(seed, n, f"sg{j}") % 2]
        acc = ["required", "not_required"][h(seed, n, f"sa{j}") % 2]
        students.append({"name": name, "gender": gender, "accessibility": acc})
    facts = {"rooms": rooms, "students": students}
    style = h(seed, n, "style") % 3
    text = render(facts, style, seed, n)
    return text, facts


def render(facts, style, seed, n):
    lines = []
    if style == 0:
        lines.append("Residence hall room inventory (room register):")
        for k, r in enumerate(facts["rooms"]):
            wl = WING_LABEL[r["wing"]][h(seed, n, f"wl{k}") % 2]
            tl = TYPE_LABEL[r["room_type"]][h(seed, n, f"tl{k}") % 2]
            beds = str(r["beds"])
            if r["beds"] >= 1000:
                beds = f"{r['beds']:,}"
            lines.append(f"| Room {r['room']} | {wl} | {tl} | beds {beds} | filled {r['filled']} |")
        lines.append("")
        lines.append("Waiting list (in order):")
        for k, s in enumerate(facts["students"]):
            gl = GENDER_LABEL[s["gender"]][h(seed, n, f"gl{k}") % 2]
            al = ACC_LABEL[s["accessibility"]][h(seed, n, f"al{k}") % 2]
            lines.append(f"{k + 1}. {s['name']} | gender {gl} | {al}")
    elif style == 1:
        lines.append("Housing office memo. Current hall occupancy:")
        for r in facts["rooms"]:
            wl = WING_LABEL[r["wing"]][0]
            tl = TYPE_LABEL[r["room_type"]][0]
            lines.append(f"Room {r['room']} is in the {wl}, {tl}, with {r['beds']} beds of which {r['filled']} are already taken.")
        lines.append("Students still waiting for a room, in list order:")
        for s in facts["students"]:
            gl = GENDER_LABEL[s["gender"]][0]
            al = ACC_LABEL[s["accessibility"]][0]
            lines.append(f"{s['name']}: {gl}, {al}.")
    else:
        lines.append("Packet A - hall inventory")
        for r in facts["rooms"]:
            wl = WING_LABEL[r["wing"]][1]
            tl = TYPE_LABEL[r["room_type"]][1]
            lines.append(f"- {r['room']}: {wl} / {tl} / capacity {r['beds']} / occupied {r['filled']}")
        lines.append("Packet B - waiting list")
        for k, s in enumerate(facts["students"]):
            gl = GENDER_LABEL[s["gender"]][1]
            al = ACC_LABEL[s["accessibility"]][1]
            lines.append(f"  {k + 1}) {s['name']} ({gl}; {al})")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seen = set()
    out = []
    for n in range(args.per_task):
        for attempt in range(50):
            text, facts = make_case(args.seed, n * 100 + attempt)
            key = " ".join(text.lower().split())
            if key not in seen:
                seen.add(key)
                break
        row = {"id": f"d-s{args.seed}-t944-{n:02d}", "sample_no": 944,
               "input": text, "facts": facts}
        out.append(json.dumps(row, ensure_ascii=False))
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
