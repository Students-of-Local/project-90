import argparse
import hashlib
import json

FIRST = ["Nell", "Hugo", "Pia", "Soren", "Callum", "Greta", "Nils", "Amina", "Maren", "Paolo",
         "Esme", "Rohan", "Lila", "Yusuf", "Freya", "Ivan", "Nora", "Cem", "Ruth", "Otto"]
LAST = ["Carrow", "Pembrake", "Solberg", "Okoye", "Varga", "Lindholm", "Moreau", "Adler", "Costa", "Rahman",
        "Bergstrom", "Ibarra", "Novak", "Elwood", "Sato", "Dumont", "Keller", "Farooq", "Bennett", "Cho"]
SCHOOLS = ["Cedar Hollow Preschool", "Westbridge Early Childhood Center", "Larkspur Integrated Preschool",
           "North Pier Early Learning", "Elm Yard Preschool", "Bright Cove Early Childhood Site"]
TEACHERS = ["Ms. Pell", "Mr. Okada", "Ms. Brant", "Mr. Silva", "Ms. Corwin", "Mr. Adeyemi", "Ms. Holst", "Mr. Ferreira"]
PROVIDERS = ["speech therapist", "occupational therapist", "physical therapist", "special education teacher"]
SERVICES = ["speech-language therapy", "occupational therapy", "physical therapy", "specialized instruction"]
ROOMS = ["Room B", "Room C", "Room D", "Room F", "Room H"]
PREFIXES = ["CH-", "LN-", "BR-", "WF-", "HD-", "YM-"]
REQS = [45, 60, 75, 90, 120, 150, 180, 210, 240, 300, 360, 450]
DELTAS = [-120, -90, -60, -45, -30, 30, 45, 60, 90, 120, 180, 300]
MONTHS = ["January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
LETTERS = "abcdefghijklmnopqrstuvwxyz"
NOTES = [
    "A loose picture-card reminder sits in the pocket.",
    "The bus harness note stays on the clipboard.",
    "Snack seating was updated on the class list.",
]
GOALS = [
    "Communication goal: greet a peer during arrival.",
    "Motor goal: use the railing on the playground ramp.",
    "Social goal: join a peer at the water table.",
]
FRAMES = [
    "Checked item states {cue}.",
    "The open folder shows {cue}.",
    "Handwritten line: {cue}.",
    "Clipped slip says {cue}.",
    "Record note, {cue}.",
]
AUTHS = [
    "Laws on preschool special education require the teacher to maintain an accurate and complete student record. The teacher does that by checking the folder papers and setting the logged minutes beside the IEP minutes.",
    "District policies on preschool special education require the teacher to maintain an accurate and complete student record. The teacher does that by checking the folder papers and setting the logged minutes beside the IEP minutes.",
    "Administrative regulations on preschool special education require the teacher to maintain an accurate and complete student record. The teacher does that by checking the folder papers and setting the logged minutes beside the IEP minutes.",
]
# iep, signature, evaluation, minutes match the weekly figure
PLAN = [
    ("absent", "absent", "absent", False),
    ("present", "absent", "present", True),
    ("absent", "present", "absent", False),
    ("present", "present", "present", True),
    ("present", "present", "present", False),
    ("present", "present", "absent", True),
    ("absent", "absent", "present", False),
    ("absent", "present", "present", True),
    ("present", "absent", "absent", False),
    ("present", "present", "present", True),
]
AUTH_I = [0, 1, 2, 2, 1, 0, 1, 0, 2, 0]
SESSION = [
    "{day} with {who} for {service} in {room}, delivered {shown} minutes.",
    "{day} entry: {who} saw the child in {room} and wrote {shown} minutes of {service}.",
    "{day} block in {room}, where {who} provided {service} lasting {shown} minutes.",
    "On {day} the {who} recorded {shown} minutes of {service} while the child was in {room}.",
    "{day} log from {room}: {who} listed {shown} minutes of {service}.",
]


def dig(seed, n):
    return int(hashlib.sha256(f"{seed}-{n}".encode()).hexdigest(), 16)


def pick(seq, seed, n):
    return seq[dig(seed, n) % len(seq)]


def show(n):
    if n >= 1000:
        return f"{n:,}"
    return str(n)


def stamp_of(seed, n):
    h = dig(seed, n)
    chars = []
    for j in range(4):
        chars.append(LETTERS[(h >> (4 * j)) % 26])
    return "".join(chars)


def split_total(total, seed, i):
    cap = max(1, total // 15)
    hi = min(4, cap)
    lo = 1 if hi < 2 else 2
    k = lo + dig(seed, f"{i}-parts") % (hi - lo + 1)
    base = total // k
    rem = total % k
    parts = []
    for j in range(k):
        parts.append(base + (1 if j < rem else 0))
    return parts


def logged_for(required, match, seed, i):
    if match:
        return required
    logged = required + DELTAS[dig(seed, f"{i}-delta") % len(DELTAS)]
    if logged < 30:
        logged = required + 30
    if logged == required:
        logged = required + 45
    return logged


def long_date(seed, n, banned):
    month_i = dig(seed, f"{n}-mo") % 12
    day = 1 + dig(seed, f"{n}-dy") % 27
    for _ in range(27):
        if day not in banned:
            return f"{MONTHS[month_i]} {day}, 2026"
        day = day % 27 + 1
    return f"{MONTHS[month_i]} 8, 2026"


def cue_body(kind, value, i, when):
    if kind == "iep":
        if value == "present":
            if i % 2 == 0:
                return "iep date on file"
            return "iep dated " + when
        if i % 2 == 0:
            return "no iep date"
        return "iep date missing"
    if kind == "sig":
        if value == "present":
            if i % 2 == 0:
                return "signed by parent"
            return "parent signature on file"
        if i % 2 == 0:
            return "unsigned"
        return "no parent signature"
    if value == "present":
        return "evaluation report on file"
    return "no evaluation report"


def session_lines(parts, service, room, who, style):
    lines = []
    for j, minutes in enumerate(parts):
        lines.append(SESSION[style].format(
            day=DAYS[j % 5], who=who, service=service, room=room, shown=show(minutes),
        ))
    return lines


def pack(p, lines):
    lines.append(p["goal"])
    lines.append(p["note"])
    lines.append("Clerk mark " + p["stamp"])
    return "\n".join(lines)


def layout_monitoring(p):
    return pack(p, [
        "STATE PRESCHOOL MONITORING FOLDER",
        p["school"],
        p["authority"],
        "",
        "Week being filed: " + p["when"],
        "Teacher " + p["teacher"] + " keeps the jacket in " + p["room"] + ".",
        "",
        "Child on the record",
        p["name"],
        "Record number",
        p["sid"],
        "",
        "Papers checked while the folder was open",
        *p["cues"],
        "",
        "Service grid",
        p["req_line"],
        "Log kept by the " + p["provider"],
        *p["sessions"],
        p["sum_line"],
    ])


def layout_memo(p):
    return pack(p, [
        "MEMORANDUM",
        "Early childhood records desk",
        "Site: " + p["school"],
        "From: " + p["teacher"],
        p["authority"],
        "",
        "Please file this weekly update for the week of " + p["when"] + ".",
        "The preschooler named on the enrollment card is " + p["name"] + ".",
        "The record number printed on that card is " + p["sid"] + ".",
        "",
        "Policy checklist copied into the memo",
        *p["cues"],
        "",
        p["req_line"],
        "Sessions the provider turned in",
        *p["sessions"],
        p["sum_line"],
        "Class group: " + p["room"] + ".",
    ])


def layout_jacket(p):
    return pack(p, [
        "FILE JACKET",
        p["school"] + " / " + p["room"] + " / " + p["teacher"],
        p["authority"],
        "",
        "Regulation checklist clipped inside the jacket",
        *p["cues"],
        "",
        "Name written on the jacket tab: " + p["name"],
        "Number written on the jacket tab: " + p["sid"],
        "Week of " + p["when"],
        "",
        "Timesheet clipped behind the checklist",
        *p["sessions"],
        p["sum_line"],
        p["req_line"],
    ])


def layout_notebook(p):
    return pack(p, [
        "PRESCHOOL RECORD NOTEBOOK",
        p["teacher"] + " at " + p["school"],
        p["authority"],
        "",
        "I updated the record on " + p["when"] + " for the child " + p["name"] + ".",
        "The number on the notebook tab is " + p["sid"] + ".",
        "Group: " + p["room"] + ".",
        "",
        "What I saw in the folder",
        *p["cues"],
        "",
        "What I copied off the service grid",
        p["req_line"],
        "What I copied off the provider log",
        *p["sessions"],
        p["sum_line"],
    ])


def layout_insert(p):
    return pack(p, [
        "CUMULATIVE FOLDER INSERT",
        p["school"],
        "Insert week: " + p["when"],
        "",
        "Services recorded on the insert",
        *p["sessions"],
        p["sum_line"],
        p["req_line"],
        "",
        "Papers found in the folder when the insert was added",
        *p["cues"],
        "",
        "Child named on the insert",
        p["name"],
        "Identifier on the insert",
        p["sid"],
        "Filed by " + p["teacher"] + " for " + p["room"] + ".",
        p["authority"],
    ])


def layout_email(p):
    return pack(p, [
        "From: " + p["teacher"],
        "To: preschool records file",
        "Site: " + p["school"],
        "Sent for the week of " + p["when"],
        "",
        p["authority"],
        "Please put this note in the student record for " + p["name"] + ".",
        "Identifier under the name on the face sheet: " + p["sid"] + ".",
        "",
        "I looked through the folder before writing.",
        *p["cues"],
        "",
        p["req_line"],
        "What I logged from the provider sheet",
        *p["sessions"],
        p["sum_line"],
        "The class meets in " + p["room"] + ".",
    ])


def layout_closeout(p):
    return pack(p, [
        "CASELOAD CLOSEOUT",
        p["school"],
        "Closeout week " + p["when"],
        p["authority"],
        "",
        "Log copied first",
        *p["sessions"],
        p["sum_line"],
        "",
        "IEP service grid copied second",
        p["req_line"],
        "",
        "Folder papers copied third, in the order they were checked",
        *p["cues"],
        "",
        "Pupil name on the closeout: " + p["name"],
        "Pupil number on the closeout: " + p["sid"],
        "Staff: " + p["teacher"] + " / " + p["room"],
    ])


def layout_followup(p):
    return pack(p, [
        "IEP FOLLOW-UP NOTE",
        "Filed by " + p["teacher"] + " at " + p["school"],
        "Note date " + p["when"],
        "",
        "Child name on the sign-in sheet",
        p["name"],
        "Number beside that name",
        p["sid"],
        "",
        p["authority"],
        "Papers the team looked at",
        *p["cues"],
        "",
        p["req_line"],
        "Sessions since the meeting, kept by the " + p["provider"],
        *p["sessions"],
        p["sum_line"],
        "The child is in " + p["room"] + ".",
    ])


def layout_routing(p):
    return pack(p, [
        "RECORDS ROOM ROUTING SLIP",
        "Destination: preschool cabinet at " + p["school"],
        "Slip week " + p["when"],
        p["authority"],
        "",
        "Attached timesheet",
        *p["sessions"],
        p["sum_line"],
        "",
        "IEP minute line copied onto the slip",
        p["req_line"],
        "",
        "Papers the clerk confirmed before routing",
        *p["cues"],
        "",
        "Who: " + p["name"],
        "Which record: " + p["sid"],
        "Staff: " + p["teacher"] + " / " + p["room"],
    ])


def layout_weekly(p):
    return pack(p, [
        "WEEKLY FILE JACKET UPDATE",
        p["school"] + " / " + p["teacher"],
        "Update for " + p["when"],
        "",
        "Preschooler: " + p["name"],
        "File number: " + p["sid"],
        "Class: " + p["room"],
        "",
        p["authority"],
        "Inside the jacket this week",
        *p["cues"],
        "",
        p["service_line"],
        p["req_line"],
        "Provider lines the teacher added tonight",
        *p["sessions"],
        p["sum_line"],
    ])


LAYOUTS = [
    layout_monitoring, layout_memo, layout_jacket, layout_notebook, layout_insert,
    layout_email, layout_closeout, layout_followup, layout_routing, layout_weekly,
]


def unique_name(seed, i, used):
    k = 0
    while True:
        name = pick(FIRST, seed, f"{i}-first-{k}") + " " + pick(LAST, seed, f"{i}-last-{k}")
        if k > 20:
            name = name + " " + LETTERS[k % 26]
        if name not in used:
            used.add(name)
            return name
        k += 1


def unique_id(seed, i, used):
    k = 0
    while True:
        sid = pick(PREFIXES, seed, f"{i}-pre-{k}") + str(10000 + dig(seed, f"{i}-sid-{k}") % 90000)
        if sid not in used:
            used.add(sid)
            return sid
        k += 1


def build(seed, i, used_names, used_ids):
    iep, sig, ev, match = PLAN[i % 10]
    if i % 10 == 3:
        required = 1500
        logged = 1500
    elif i % 10 == 4:
        required = 1200
        logged = 1350
    else:
        required = pick(REQS, seed, f"{i}-req")
        logged = logged_for(required, match, seed, i)
    if i % 10 == 4:
        parts = [1050, 300]
    else:
        parts = split_total(logged, seed, i)
    if sum(parts) != logged or (match and logged != required) or ((not match) and logged == required):
        raise SystemExit(1)
    if any(part <= 0 for part in parts):
        raise SystemExit(1)
    name = unique_name(seed, i, used_names)
    sid = unique_id(seed, i, used_ids)
    if required >= 900:
        service = "specialized instruction"
        provider = "special education teacher"
    else:
        service = pick(SERVICES, seed, f"{i}-svc")
        provider = pick(PROVIDERS, seed, f"{i}-prov")
    room = pick(ROOMS, seed, f"{i}-rm")
    banned = set(parts)
    banned.add(required)
    banned.add(logged)
    when = long_date(seed, f"{i}-when", banned)
    frame = FRAMES[i % len(FRAMES)]
    cues = [
        frame.format(cue=cue_body("iep", iep, i, when)),
        frame.format(cue=cue_body("sig", sig, i, when)),
        frame.format(cue=cue_body("ev", ev, i, when)),
    ]
    p = {
        "name": name,
        "sid": sid,
        "school": pick(SCHOOLS, seed, f"{i}-sch"),
        "teacher": pick(TEACHERS, seed, f"{i}-tch"),
        "room": room,
        "provider": provider,
        "when": when,
        "authority": AUTHS[AUTH_I[i % 10]],
        "cues": cues,
        "goal": GOALS[i % 3],
        "note": pick(NOTES, seed, f"{i}-note"),
        "stamp": stamp_of(seed, f"{i}-stamp"),
        "service_line": "Service named on the grid: " + service + ".",
        "req_line": (
            "The IEP service grid filed in this packet schedules " + show(required)
            + " minutes of " + service + " across the school week for this preschooler."
        ),
        "sum_line": (
            "Adding every session length on the log gives " + show(logged)
            + " minutes for the week the teacher is filing."
        ),
        "sessions": session_lines(parts, service, room, provider, i % 5),
    }
    text = LAYOUTS[i % 10](p)
    facts = {
        "student": {"student_id": sid, "name": name},
        "required_items": {
            "iep_date": iep,
            "parent_signature": sig,
            "evaluation_report": ev,
        },
        "service_minutes": {"required_per_week": required, "logged_total": logged},
    }
    return {"id": f"v-t699-{i:02d}", "sample_no": 699, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    used_names = set()
    used_ids = set()
    seen = set()
    for i in range(args.per_task):
        row = build(str(args.seed), i, used_names, used_ids)
        text = row["input"]
        key = " ".join(text.lower().split())
        bump = 0
        while key in seen:
            bump += 1
            text = row["input"] + "\nExtra filing note " + stamp_of(args.seed, f"{i}-bump-{bump}")
            key = " ".join(text.lower().split())
        seen.add(key)
        row["input"] = text
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
