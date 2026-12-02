#!/usr/bin/env python3
"""Development case generator for family s0944 (residence hall room assignment).

Prints one JSON object per line: {"id", "sample_no", "input", "facts"}.
"""
import argparse
import hashlib
import json

SAMPLE_NO = 944
TASK_TAG = "t944"

FIRST_NAMES = [
    "Dana", "Priya", "Lee Ann", "Omar", "Tom", "Harbor", "Mei Lin", "Jon",
    "Sofia", "Kwame", "Ruth", "Ibrahim", "Yuki", "Callum", "Ana", "Marcus",
]
LAST_NAMES = [
    "Whitfield", "Natarajan", "Cho", "Haddad", "Brisk", "Reyes", "Tan", "Ellis",
    "Okafor", "Lindqvist", "Moreau", "Farouk", "Sato", "Gallagher", "Duarte", "Price",
]
WINGS = ["north_wing", "south_wing", "east_wing"]
WING_TEXT = {"north_wing": "North Wing", "south_wing": "South Wing", "east_wing": "East Wing"}
CLASS_TEXT = {
    "first_year": ["first-year", "freshman"],
    "sophomore": ["sophomore"],
    "junior": ["junior"],
    "senior": ["senior"],
}
CLASSES = ["first_year", "sophomore", "junior", "senior"]


def h(seed, n, salt=""):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def make_case(seed, n):
    k = h(seed, n, "size")
    n_students = 3 + (k % 6)          # 3..8 applicants
    n_rooms = 3 + ((k // 7) % 5)      # 3..7 rooms

    # Rooms
    rooms = []
    used_numbers = set()
    for i in range(n_rooms):
        base = 100 + (h(seed, n, f"rn{i}") % 9) * 100 + (h(seed, n, f"rm{i}") % 40)
        num = base
        while num in used_numbers:
            num += 1
        used_numbers.add(num)
        wing = pick(WINGS, seed, n, f"rw{i}")
        beds = 1 + (h(seed, n, f"rb{i}") % 3)
        held = h(seed, n, f"rh{i}") % (beds + 1)
        if held == beds and beds > 0 and (h(seed, n, f"rhh{i}") % 2):
            held = beds - 1
        acc = (h(seed, n, f"ra{i}") % 4 == 0)
        status = "out_of_service" if (h(seed, n, f"ro{i}") % 6 == 0) else "available"
        rooms.append({
            "number": num,
            "wing": wing,
            "beds": beds,
            "held_beds": held,
            "room_type": "accessible" if acc else "standard",
            "status": status,
        })

    # Students
    students = []
    used_app = set()
    used_names = set()
    for i in range(n_students):
        fn = pick(FIRST_NAMES, seed, n, f"sf{i}")
        ln = pick(LAST_NAMES, seed, n, f"sl{i}")
        name = f"{fn} {ln}"
        if name in used_names:
            name = f"{fn} {ln} Jr"
        used_names.add(name)
        app = 1 + (h(seed, n, f"sa{i}") % 40)
        while app in used_app:
            app += 1
        used_app.add(app)
        students.append({
            "name": name,
            "eligible_wing": pick(WINGS, seed, n, f"sw{i}"),
            "class_year": pick(CLASSES, seed, n, f"sc{i}"),
            "app_no": app,
            "accessibility_need": "required" if (h(seed, n, f"sn{i}") % 4 == 0) else "none",
        })

    facts = {"students": students, "rooms": rooms}
    text = render(seed, n, students, rooms)
    return text, facts


def render(seed, n, students, rooms):
    use_commas = (h(seed, n, "comma") % 2 == 0)
    lines = []
    lines.append("Residence hall housing packet for the coming term.")
    lines.append("")
    lines.append("Room inventory:")
    for r in rooms:
        status_txt = "available" if r["status"] == "available" else "out of service"
        type_txt = "ADA accessible" if r["room_type"] == "accessible" else "standard"
        lines.append(
            f"Room {r['number']} | {WING_TEXT[r['wing']]} | beds {r['beds']} | "
            f"held by returning residents {r['held_beds']} | {type_txt} | {status_txt}"
        )
    lines.append("")
    lines.append("Applicant roster (in packet order):")
    for s in students:
        cls = CLASS_TEXT[s["class_year"]][h(seed, n, s["name"]) % len(CLASS_TEXT[s["class_year"]])]
        acc = "ADA: required" if s["accessibility_need"] == "required" else "ADA: none"
        app_txt = str(s["app_no"])
        if use_commas and s["app_no"] >= 1000:
            app_txt = f"{s['app_no']:,}"
        lines.append(
            f"{s['name']} | application {app_txt} | {cls} | eligible for {WING_TEXT[s['eligible_wing']]} | {acc}"
        )
    lines.append("")
    lines.append("Assign each applicant to a room in their eligible wing, in application-number order, or place them on the waitlist.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        text, facts = make_case(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-{TASK_TAG}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
