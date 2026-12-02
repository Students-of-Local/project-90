import argparse
import datetime
import hashlib
import json

SAMPLE_NO = 218

PLACES = [
    "Aldermere", "Brackenfell", "Cinderwell", "Doveton", "Elmridge",
    "Fallowfield", "Graylock", "Hadleigh", "Ivyford", "Jasperton",
]
WORKS = [
    "Archive Wing", "Clinic Fit Out", "Depot Canopy", "Elevator Bank", "Fiber Hut",
    "Gallery Roof", "Hangar Slab", "Intake Plant", "Jetty Walk", "Kiln House",
]
SUFFIXES = [
    "Redwood", "Birch", "Hemlock", "Alder", "Spruce",
    "Poplar", "Willow", "Aspen", "Laurel", "Rowan",
]
CLERKS = [
    "June Pell", "Harun Voss", "Edie Kline", "Marco Beltran", "Sable Quinn",
    "Ivor Chance", "Nia Brooks", "Theo Marlow", "Willa Trent", "Gus Pomeroy",
]
MILESTONES = [
    "Badge reader install", "Boiler house piping", "Canopy steel set", "Cooling tower fill",
    "Dock leveler swap", "Fire pump startup", "Lab casework set", "Nurse call wiring",
    "Roof membrane lay", "Stack probe test", "Storm lateral tie", "Wayfinding signage",
    "Access gate loop", "Sterile store shelving", "Irrigation main tap", "Switchgear landing",
    "Elevator cab skin", "Loading apron pour", "Fiber backbone pull", "Parking lot lighting",
]
# Closed count, then package size. Includes empty, partial, full, and over-reported packages.
COUNT_ROWS = [
    [(1, 2)],
    [(4, 4), (0, 3)],
    [(1860, 1860), (2, 7), (0, 0), (5, 9)],
    [(0, 0), (3, 3), (8, 5)],
    [(14, 20), (12, 9), (6, 6), (1, 1), (0, 2)],
    [(3050, 4200), (11, 11)],
    [(2, 2), (7, 10), (0, 15), (9, 9), (4, 8), (3, 3)],
    [(0, 1)],
    [(22, 30), (40, 40), (1, 4)],
    [(1240, 1500), (8, 8), (0, 6), (15, 10)],
]


class Bag:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def draw(self, mod):
        base = hashlib.sha256(f"{self.seed}-{self.n}".encode()).digest()
        raw = hashlib.sha256(base + str(self.k).encode()).digest()
        self.k += 1
        return int.from_bytes(raw[:8], "big") % mod


def shuffled(rng, items):
    pool = list(items)
    for k in range(len(pool) - 1, 0, -1):
        j = rng.draw(k + 1)
        pool[k], pool[j] = pool[j], pool[k]
    return pool


def show(n, commas):
    if commas and n >= 1000:
        return f"{n:,}"
    return str(n)


def commas_for(i):
    return (i % 10) != 5


def dates_for(i, j):
    slot = i % 10
    if slot == 0 and j == 0:
        planned = datetime.date(2026, 4, 16)
        return planned, planned + datetime.timedelta(days=1)
    if slot == 1 and j == 0:
        planned = datetime.date(2026, 7, 8)
        return planned, planned - datetime.timedelta(days=1)
    if slot == 7 and j == 0:
        return datetime.date(2024, 2, 29), datetime.date(2024, 3, 1)
    if slot == 8 and j == 0:
        return datetime.date(2025, 12, 31), datetime.date(2026, 1, 2)
    origin = datetime.date(2024, 6, 3) + datetime.timedelta(days=(i * 37 + j * 19) % 800)
    mode = (i + j) % 3
    if mode == 0:
        delta = (2, 6, 11, 18, 27, 45, 80)[(i + 2 * j) % 7]
    elif mode == 1:
        delta = -(2, 4, 9, 15, 21, 33)[(i + j) % 6]
    else:
        delta = 0
    return origin, origin + datetime.timedelta(days=delta)


def r_minutes(project, rows, clerk, aide):
    lines = [
        "Weekly control meeting minutes",
        f"Chair {clerk}. Recorder {aide}.",
        "These minutes are the milestone watch and the deliverable item count.",
        "Visitor parking was discussed and then dropped from the agenda.",
        f"The packet under review names {project} as the job.",
        "",
    ]
    for row in rows:
        lines.extend([
            f"Trade package {row['name']} is the milestone under watch.",
            f"The planned finish sits on {row['planned_date']}.",
            f"The actual finish entered in the log is {row['actual_date']}.",
            f"Deliverable items closed number {row['c']}.",
            f"Deliverable items on the milestone number {row['t']}.",
            "The note was filed with no vote.",
            "",
        ])
    lines.append("Adjourned when the last package had been read.")
    return "\n".join(lines)


def r_export(project, rows, clerk, aide):
    lines = [
        "SCHEDULE WORKBOOK EXPORT",
        f"Prepared by {clerk} for {aide}.",
        "Purpose of this sheet: monitor milestones and deliverable items.",
        "Delimiter is a semicolon. Cost columns were stripped before the export.",
        f"Job {project}",
        "Column order: milestone; actual finish; planned finish; items on the milestone; items closed.",
        "",
    ]
    for row in rows:
        lines.append(
            f"{row['name']}; {row['actual_date']}; {row['planned_date']}; {row['t']}; {row['c']}"
        )
    lines.append("")
    lines.append("End of workbook export.")
    return "\n".join(lines)


def r_transmittal(project, rows, clerk, aide):
    lines = [
        "TRANSMITTAL SLIP",
        f"From {clerk}",
        f"Checked by {aide}",
        "Subject: milestone watch and deliverable package count.",
        f"File this under {project}.",
        "Figures below are item counts, never dollars.",
        "",
    ]
    for row in rows:
        lines.extend([
            f"Work package {row['name']}",
            f"Planned finish {row['planned_date']}",
            f"Actual finish {row['actual_date']}",
            f"See figure {row['c']} for deliverable items closed",
            f"See figure {row['t']} for deliverable items on the milestone",
            "",
        ])
    lines.append("No other packages were transmitted with this slip.")
    return "\n".join(lines)


def r_scratch(project, rows, clerk, aide):
    lines = [
        "CONTROLS SCRATCH PAD",
        f"Writer {clerk}. Reviewer {aide}.",
        "Each block lists package size, then closure, then actual finish, then planned finish, then the milestone name.",
        "This pad is the milestone and deliverable monitor for the week.",
        f"Job title {project}",
        "",
    ]
    for row in rows:
        lines.extend([
            f"{row['t']} deliverable items sit on the milestone",
            f"{row['c']} deliverable items are closed",
            f"actual finish {row['actual_date']}",
            f"planned finish {row['planned_date']}",
            f"milestone name {row['name']}",
            "",
        ])
    lines.append("Scratch pad stops there.")
    return "\n".join(lines)


def r_letter(project, rows, clerk, aide):
    lines = [
        project,
        "Owner monthly letter",
        f"Drafted by {clerk} and copied to {aide}.",
        "This letter monitors milestones and deliverable items for the month.",
        "The cost report is bound separately and is not repeated here.",
        "",
    ]
    for row in rows:
        lines.append(
            f"On milestone {row['name']}, the planned finish is dated {row['planned_date']} "
            f"and the actual finish is dated {row['actual_date']}. "
            f"We have closed {row['c']} deliverable items. "
            f"The milestone lists {row['t']} deliverable items."
        )
        lines.append("")
    lines.append("Please return comments before the next owner meeting.")
    return "\n".join(lines)


def r_note(project, rows, clerk, aide):
    lines = [
        f"Note from {clerk} to {aide}",
        "Please drop this in the control folder.",
        f"I walked the deliverable log for {project} with the superintendent.",
        "One milestone per paragraph, in the order I heard the finishes.",
        "",
    ]
    for row in rows:
        lines.append(
            f"Heard actual finish {row['actual_date']} for milestone {row['name']}, "
            f"with deliverable items closed called as {row['c']}, "
            f"against planned finish {row['planned_date']}, "
            f"and the milestone carries {row['t']} deliverable items."
        )
        lines.append("")
    lines.append("That was the whole walk.")
    return "\n".join(lines)


def r_daily(project, rows, clerk, aide):
    lines = [
        "SUPERINTENDENT DAILY LOG",
        f"Day book kept by {clerk}. Copied to {aide}.",
        f"Project cited in the header block is {project}.",
        "Weather was calm and the crane stayed down for a mechanical check.",
        "The entries below monitor milestones and deliverable items.",
        "",
    ]
    for row in rows:
        lines.extend([
            f"Entry for milestone {row['name']}.",
            f"Package carries {row['t']} deliverable items.",
            f"Planned finish {row['planned_date']}.",
            f"Closed tally reads {row['c']}.",
            f"Actual finish {row['actual_date']}.",
            "Voice memo on this entry was faint and was not transcribed.",
            "End of entry.",
            "",
        ])
    lines.append("Log closed for the day.")
    return "\n".join(lines)


def r_form(project, rows, clerk, aide):
    lines = [
        "PMO FORM KB",
        "Milestone and deliverable monitor",
        f"Form filled by {clerk}",
        f"Spot check by {aide}",
        f"Project name field {project}",
        "",
    ]
    for row in rows:
        lines.extend([
            "Block start",
            f"Actual finish field {row['actual_date']}",
            f"Milestone name field {row['name']}",
            f"Deliverable items closed field {row['c']}",
            f"Planned finish field {row['planned_date']}",
            f"Deliverable items on the milestone field {row['t']}",
            "Block end",
            "",
        ])
    lines.append("Form KB has no continuation page.")
    return "\n".join(lines)


def r_appendix(project, rows, clerk, aide):
    lines = [
        "APPENDIX C",
        "Schedule extract from the control binder",
        f"Binder section for {project}",
        f"Reader {clerk}. Filing clerk {aide}.",
        "Ignore the cost tabs. This extract monitors milestones and deliverable items.",
        "Column order is planned finish, actual finish, milestone, items closed, items on the milestone.",
        "",
    ]
    for row in rows:
        lines.append(
            f"{row['planned_date']} // {row['actual_date']} // {row['name']} // {row['c']} // {row['t']}"
        )
    lines.append("")
    lines.append("End of appendix.")
    return "\n".join(lines)


def r_transcript(project, rows, clerk, aide):
    lines = [
        project,
        "CONTROLS CALL TRANSCRIPT",
        f"Facilitator {aide}",
        f"{clerk} kept the notes.",
        "The call monitors milestones and deliverable items.",
        "Side talk about lunch was left out.",
        "",
    ]
    for row in rows:
        lines.extend([
            f"{aide}: How many deliverable items sit on milestone {row['name']}?",
            f"{clerk}: The sheet lists {row['t']}.",
            f"{aide}: What actual finish was posted?",
            f"{clerk}: Actual finish {row['actual_date']}.",
            f"{aide}: How many deliverable items are closed?",
            f"{clerk}: Closure tally reads {row['c']}.",
            f"{aide}: What planned finish did the sponsor set?",
            f"{clerk}: Planned finish {row['planned_date']}.",
            "",
        ])
    lines.append("The call ended there.")
    return "\n".join(lines)


RENDERERS = [
    r_minutes, r_export, r_transmittal, r_scratch, r_letter,
    r_note, r_daily, r_form, r_appendix, r_transcript,
]


def build(seed, i):
    rng = Bag(seed, i)
    place = PLACES[rng.draw(len(PLACES))]
    work = WORKS[rng.draw(len(WORKS))]
    project = f"{place} {work} {SUFFIXES[i % 10]}"
    first = rng.draw(len(CLERKS))
    second = (first + 1 + rng.draw(len(CLERKS) - 1)) % len(CLERKS)
    clerk, aide = CLERKS[first], CLERKS[second]
    names = shuffled(rng, MILESTONES)
    commas = commas_for(i)
    rows = []
    for j, (closed, total) in enumerate(COUNT_ROWS[i % 10]):
        planned, actual = dates_for(i, j)
        rows.append({
            "name": names[j],
            "planned_date": planned.isoformat(),
            "actual_date": actual.isoformat(),
            "deliverables_complete": closed,
            "deliverables_total": total,
            "c": show(closed, commas),
            "t": show(total, commas),
        })
    text = RENDERERS[i % 10](project, rows, clerk, aide)
    facts = {
        "project_name": project,
        "milestones": [
            {
                "name": row["name"],
                "planned_date": row["planned_date"],
                "actual_date": row["actual_date"],
                "deliverables_complete": row["deliverables_complete"],
                "deliverables_total": row["deliverables_total"],
            }
            for row in rows
        ],
    }
    return text, facts


def make_id(seed, i):
    tag = hashlib.sha256(f"{seed}-{i}".encode()).hexdigest()[:12]
    return f"v-218-{tag}-{i:02d}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    for i in range(args.per_task):
        text, facts = build(str(args.seed), i)
        row = {"id": make_id(str(args.seed), i), "sample_no": SAMPLE_NO, "input": text, "facts": facts}
        print(json.dumps(row))


if __name__ == "__main__":
    main()
