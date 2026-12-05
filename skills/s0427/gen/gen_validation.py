#!/usr/bin/env python3
"""Blind validation cases for creating robot program and parameter backups."""

import argparse
import hashlib
import json
import sys
from datetime import date, timedelta

SAMPLE_NO = 427

ROBOTS = [
    "Seam Weld Cell R2",
    "Crate Pallet Arm",
    "Paint Booth East",
    "Stud Assembly Cell",
    "Flash Deburr Arm",
    "Press Tend Cell",
    "Bead Glue Gantry",
    "Lathe Load Arm",
    "Case Pack Cell",
    "Hood Spot Gantry",
]

PROGRAMS = [
    "JOB_WELD.TP",
    "PATH_PICK.TP",
    "MAIN_CYCLE.LS",
    "HOME_SAFE.TP",
    "UNLOAD_A.LS",
    "PLACE_SEQ.TP",
    "BEAD_PATH.LS",
    "BURR_CLEAN.TP",
    "DRILL_ROW.LS",
    "PACK_LAYER.TP",
    "INDEX_MOVE.LS",
    "TEACH_SAFE.TP",
]

PARAMS = [
    "SYS_VARS.SV",
    "home_pos.vr",
    "CAM_OFF.CFG",
    "map_din.io",
    "TOOL_A.VR",
    "PAYLOAD.SV",
    "ZONE_DCS.CFG",
    "NUM_REG.VR",
    "FRAME_U.VR",
    "MACRO_IO.CF",
    "BRAKE_SET.DAT",
    "CELLNOTE.TXT",
]

SET_STEMS = [
    "KEEP_A",
    "KEEP_B",
    "KEEP_C",
    "ROLL_A",
    "ROLL_B",
    "ROLL_C",
    "COPY_A",
    "COPY_B",
    "SAFE_A",
    "SAFE_B",
    "TAPE_A",
    "TAPE_B",
    "VAULT_A",
    "VAULT_B",
    "DISK_A",
    "DISK_B",
]

PREPARERS = [
    "Alden Brooks",
    "Casey Dunn",
    "Ellis Hart",
    "Finley Cole",
    "Gray Ives",
    "Harper Quinn",
    "Jules Lane",
    "Kerry Moss",
    "Logan Peck",
    "Milan Shaw",
]

REASONS = [
    "A weld path change and a payload parameter edit are both waiting on this copy.",
    "Process asked for the archive before the fixture trial.",
    "The cell had a servo parameter tune after crash recovery.",
    "Programming finished a new pick sequence this morning.",
    "Quality wants the parameters preserved ahead of the frame shift.",
    "The line stops at shift change and the copy has to land first.",
    "A teach pendant edit and a zone parameter update landed today.",
    "Maintenance replaced a motor and the mastering parameters may have moved.",
    "The night crew left a revised motion program on the controller.",
    "Production wants a known copy ahead of the weekend run.",
]

FILE_STYLE = ["a", "b", "c", "d", "e", "b", "d", "a", "e", "c"]
SET_STYLE = ["a", "b", "c", "d", "a", "c", "b", "d", "b", "a"]
GROUPED = {0, 2, 5, 8, 9}

MODES = {
    0: "full",
    1: "incremental",
    2: "incremental",
    3: "full",
    4: "incremental",
    5: "full",
    6: "incremental",
    7: "full",
    8: "incremental",
    9: "full",
}


class Bag:
    def __init__(self, seed, n):
        self._buf = hashlib.sha256(f"{seed}-{n}".encode()).digest()
        self._at = 0

    def _byte(self):
        if self._at >= len(self._buf):
            self._buf = hashlib.sha256(self._buf).digest()
            self._at = 0
        value = self._buf[self._at]
        self._at += 1
        return value

    def randint(self, lo, hi):
        span = hi - lo + 1
        val = 0
        for _ in range(4):
            val = (val << 8) | self._byte()
        return lo + (val % span)

    def shuffle(self, items):
        arr = list(items)
        for i in range(len(arr) - 1, 0, -1):
            j = self.randint(0, i)
            arr[i], arr[j] = arr[j], arr[i]
        return arr


def fmt_num(n, grouped):
    if grouped and n >= 1000:
        return f"{n:,}"
    return str(n)


def iso(day):
    return day.isoformat()


def file_block(files, style, grouped):
    rows = []
    for item in files:
        name = item["name"]
        size = fmt_num(item["size_kb"], grouped)
        modified = item["modified"]
        if style == "a":
            rows.append(f"{name}    {size} KB    {modified}")
        elif style == "b":
            rows.append(f"{name} is {size} KB and was last modified {modified}.")
        elif style == "c":
            rows.append(f"{modified}    {size} KB    {name}")
        elif style == "d":
            rows.append(f"file {name}, size {size} KB, modified {modified}")
        else:
            rows.append(f"{name} ({size} KB; modified {modified})")
    return "\n".join(rows)


def set_block(sets, style):
    rows = []
    for item in sets:
        name = item["name"]
        created = item["created"]
        if style == "a":
            rows.append(f"{name}    created {created}")
        elif style == "b":
            rows.append(f"{name} was created {created}.")
        elif style == "c":
            rows.append(f"created {created} under the name {name}")
        else:
            rows.append(f"set {name} (created {created})")
    return "\n".join(rows)


def render_0(p):
    return (
        "CMMS job ticket for a controller copy\n"
        "\n"
        f"Robot cell {p['robot']}\n"
        f"Opened {p['run']}\n"
        f"Prepared by {p['by']}.\n"
        "\n"
        f"Create the {p['cue']} of the robot programs and the parameters stored on this controller.\n"
        f"The last backup on record is {p['last']}. The cell schedule repeats every {p['interval']} {p['unit']}.\n"
        f"{p['reason']}\n"
        "\n"
        f"Mezzanine cabinet share: {p['free']} KB free. After today's set is written, keep {p['retain']} {p['sunit']} in total.\n"
        "\n"
        "Controller file list, listed order\n"
        f"{p['files']}\n"
        "\n"
        "Destination register, listed order\n"
        f"{p['sets']}\n"
    )


def render_1(p):
    return (
        "From the controls planner to the cell technician\n"
        "\n"
        f"Please handle this on {p['run']} for {p['robot']}.\n"
        f"Create the {p['cue']} so the robot programs and the parameters are both captured.\n"
        f"The prior copy was made {p['last']}, and scheduled copies are {p['interval']} {p['unit']} apart.\n"
        f"The controls office archive has {p['free']} KB free. Retention is {p['retain']} {p['sunit']}, and today's set counts toward that total.\n"
        f"{p['reason']}\n"
        "\n"
        "Program and parameter files currently on the controller, in listed order:\n"
        f"{p['files']}\n"
        "\n"
        "Sets already on the disk, in listed order:\n"
        f"{p['sets']}\n"
        f"Prepared by {p['by']}.\n"
    )


def render_2(p):
    return (
        "Night-shift handover for the robot archive\n"
        "\n"
        "Sets already stored, listed order\n"
        f"{p['sets']}\n"
        "\n"
        f"The cell pedestal volume has {p['free']} KB free.\n"
        f"Leave {p['retain']} {p['sunit']} on that volume, counting the set created on this run.\n"
        "\n"
        "Controller listing of robot programs and parameters, top to bottom\n"
        f"{p['files']}\n"
        "\n"
        f"Cadence on the card is every {p['interval']} {p['unit']}. Previous backup date {p['last']}.\n"
        f"Perform the {p['cue']} for {p['robot']}. Work date {p['run']}.\n"
        f"{p['reason']}\n"
        f"Prepared by {p['by']}.\n"
    )


def render_3(p):
    return (
        "Two-sheet archive packet\n"
        "\n"
        "Sheet B, destination media\n"
        f"Free space on the tape crib share is {p['free']} KB.\n"
        f"The library may hold {p['retain']} {p['sunit']} once this run is included.\n"
        "Register in listed order\n"
        f"{p['sets']}\n"
        "\n"
        "Sheet A, controller\n"
        f"Machine {p['robot']}\n"
        "Robot programs and parameters, listed order\n"
        f"{p['files']}\n"
        f"Run the {p['cue']} on {p['run']}.\n"
        f"Plant cadence is {p['interval']} {p['unit']} between copies. Last successful backup {p['last']}.\n"
        f"{p['reason']}\n"
        f"Prepared by {p['by']}.\n"
    )


def render_4(p):
    return (
        "Controller directory dump pasted into the job\n"
        "\n"
        "Robot programs and parameters, listed order\n"
        f"{p['files']}\n"
        "\n"
        f"Footer from the controller cabinet: cell {p['robot']}, this run {p['run']}.\n"
        f"Write the {p['cue']} before releasing the cell.\n"
        f"Last backup was {p['last']}. The interval on the plan is {p['interval']} {p['unit']}.\n"
        "\n"
        "Media already in the cabinet, listed order\n"
        f"{p['sets']}\n"
        f"Available space is {p['free']} KB. Do not leave more than {p['retain']} {p['sunit']}, and count the one created today.\n"
        f"{p['reason']}\n"
        f"Prepared by {p['by']}.\n"
    )


def render_5(p):
    return (
        "Maintenance bulletin for the backup window\n"
        "\n"
        f"Bulletin for {p['robot']}: perform the {p['cue']} of the robot programs and the parameters.\n"
        f"Window date {p['run']}. {p['reason']}\n"
        "\n"
        "History already on the maintenance shop shelf, listed order\n"
        f"{p['sets']}\n"
        "\n"
        f"The backup interval is {p['interval']} {p['unit']}. The prior copy was made {p['last']}.\n"
        "\n"
        "Files found on the pendant, listed order\n"
        f"{p['files']}\n"
        "\n"
        f"Shelf space remaining {p['free']} KB. Keep {p['retain']} {p['sunit']} counting today's new set.\n"
        f"Prepared by {p['by']}.\n"
    )


def render_6(p):
    return (
        "Clause record from the cell book\n"
        "\n"
        "Clause D. Media already kept, listed order\n"
        f"{p['sets']}\n"
        f"Clause B. The share has {p['free']} KB free, and the cap is {p['retain']} {p['sunit']} including the set written on this run.\n"
        f"Clause A. Create the {p['cue']} for {p['robot']} on {p['run']}. Scope is the robot programs and the parameters.\n"
        f"Repeat every {p['interval']} {p['unit']}. Last backup on record is {p['last']}.\n"
        f"{p['reason']}\n"
        "Clause C. Controller index, listed order\n"
        f"{p['files']}\n"
        f"Prepared by {p['by']}.\n"
    )


def render_7(p):
    return (
        "Radio handover from the cell technician\n"
        "\n"
        "Destination register, in the order called out\n"
        f"{p['sets']}\n"
        f"Archive share shows {p['free']} KB free.\n"
        f"We may keep {p['retain']} {p['sunit']} once today's set is counted.\n"
        "Controller file list, listed order, robot programs and parameters together\n"
        f"{p['files']}\n"
        f"Copies are scheduled every {p['interval']} {p['unit']}. Prior backup date {p['last']}.\n"
        f"Create the {p['cue']} before the line restarts.\n"
        f"Controller name {p['robot']}. This run is {p['run']}.\n"
        f"{p['reason']}\n"
        f"Prepared by {p['by']}.\n"
    )


def render_8(p):
    return (
        "Field service report on the controller copy\n"
        "\n"
        f"Service laptop notes for {p['run']}.\n"
        f"I was asked to make the {p['cue']} of the robot programs and the parameters on {p['robot']}.\n"
        f"{p['reason']} The previous backup date is {p['last']}, with {p['interval']} {p['unit']} between scheduled copies.\n"
        "\n"
        "What is already on the destination, listed order\n"
        f"{p['sets']}\n"
        "\n"
        f"The destination reports {p['free']} KB free. After this write, {p['retain']} {p['sunit']} may remain, today's set included.\n"
        "\n"
        "What the controller is holding, listed order\n"
        f"{p['files']}\n"
        f"Prepared by {p['by']}.\n"
    )


def render_9(p):
    return (
        "Archive workbook extract for the destination share\n"
        "\n"
        "Columns are touched, KB, then file. Rows stay in listed order.\n"
        f"{p['files']}\n"
        "\n"
        "Cover note under the grid\n"
        f"Create the {p['cue']} for cell {p['robot']} on {p['run']}.\n"
        "The grid mixes robot programs and parameters from the controller.\n"
        f"Last backup {p['last']}. Repeat every {p['interval']} {p['unit']}.\n"
        f"Free space {p['free']} KB. Retain {p['retain']} {p['sunit']} counting the new set.\n"
        "Existing sets, listed order\n"
        f"{p['sets']}\n"
        f"{p['reason']}\n"
        f"Prepared by {p['by']}.\n"
    )


RENDER = [
    render_0,
    render_1,
    render_2,
    render_3,
    render_4,
    render_5,
    render_6,
    render_7,
    render_8,
    render_9,
]


def choose_modified(edge, index, kind, run, last, rng):
    span = (run - last).days
    if edge == 2:
        if index == 0:
            return last
        return last - timedelta(days=rng.randint(1, 40))
    if edge == 6:
        return last + timedelta(days=rng.randint(1, span))
    if edge == 7:
        if kind == "prog":
            return run
        return last - timedelta(days=rng.randint(4, 25))
    if edge == 8:
        if index == 0:
            return min(run, last + timedelta(days=1))
        if index == 1:
            return run
        if index == 2:
            return last
        return last - timedelta(days=rng.randint(2, 18))
    if index % 3 == 1:
        return last
    if index % 3 == 2:
        return last - timedelta(days=rng.randint(1, 35))
    return last + timedelta(days=rng.randint(1, span))


def force_new_kinds(files, kinds, last, run):
    after = iso(min(run, last + timedelta(days=1)))
    last_s = iso(last)
    for kind in ("prog", "param"):
        if any(k == kind and item["modified"] > last_s for k, item in zip(kinds, files)):
            continue
        moved = False
        for k, item in zip(kinds, files):
            if k == kind and item["modified"] < last_s:
                item["modified"] = after
                moved = True
                break
        if not moved:
            for k, item in zip(kinds, files):
                if k == kind:
                    item["modified"] = after
                    break


def pick_size(rng, avoid):
    blocked = {2023, 2024, 2025, 2026, 2027}
    for _ in range(80):
        value = rng.randint(80, 9400)
        if value in avoid or value in blocked:
            continue
        avoid.add(value)
        return value
    value = 80
    while value in avoid or value in blocked:
        value += 1
    avoid.add(value)
    return value


def copy_need(files, mode, last_s):
    total = 0
    for item in files:
        if mode == "full" or item["modified"] > last_s:
            total += item["size_kb"]
    return total


def make_row(seed, n):
    rng = Bag(seed, n)
    edge = n % 10
    mode = MODES[edge]
    robot = ROBOTS[n % len(ROBOTS)]
    if n >= len(ROBOTS):
        wings = ["North", "South", "Upper", "Lower"]
        robot = robot + " " + wings[(n // len(ROBOTS)) % len(wings)]
    year = 2024 + rng.randint(0, 2)
    run = date(year, 1, 1) + timedelta(days=rng.randint(40, 300))
    gap = rng.randint(10, 36)
    last = run - timedelta(days=gap)
    if edge == 7:
        n_files = 2
        n_prog = 1
    elif edge in (1, 2, 4, 8):
        n_files = rng.randint(4, 5)
        n_prog = rng.randint(1, n_files - 1)
    else:
        n_files = rng.randint(4, 6)
        n_prog = rng.randint(1, n_files - 1)
    n_param = n_files - n_prog
    paired = [("prog", name) for name in rng.shuffle(PROGRAMS)[:n_prog]]
    paired.extend(("param", name) for name in rng.shuffle(PARAMS)[:n_param])
    paired = rng.shuffle(paired)
    kinds = [kind for kind, _name in paired]
    files = []
    for index, (kind, name) in enumerate(paired):
        modified = choose_modified(edge, index, kind, run, last, rng)
        if modified > run:
            modified = run
        files.append(
            {
                "name": name,
                "size_kb": 0,
                "modified": iso(modified),
            }
        )
    if mode == "incremental" and edge != 2:
        force_new_kinds(files, kinds, last, run)
    if edge in (0, 5, 9):
        n_sets = rng.randint(3, 5)
    elif edge == 6:
        n_sets = rng.randint(1, 3)
    else:
        n_sets = rng.randint(2, 4)
    if edge == 5:
        retain = 1
    elif edge == 6:
        retain = n_sets + 2 + rng.randint(0, 2)
    elif edge == 0:
        retain = rng.randint(1, n_sets)
    else:
        retain = rng.randint(2, n_sets + 2)
    if edge == 9:
        interval = 1
    elif edge % 2 == 0:
        interval = rng.randint(2, max(2, gap - 1))
    else:
        interval = gap + rng.randint(1, 15)
    if interval == retain:
        if edge == 0:
            retain -= 1
        elif edge == 5:
            interval += 3
        else:
            retain += 1
    deltas = [0]
    seen = {0}
    tries = 0
    while len(deltas) < n_sets and tries < 50:
        tries += 1
        delta = rng.randint(5, 200)
        if delta not in seen:
            seen.add(delta)
            deltas.append(delta)
    delta = 5
    while len(deltas) < n_sets:
        if delta not in seen:
            seen.add(delta)
            deltas.append(delta)
        delta += 1
    created_dates = [last - timedelta(days=item) for item in deltas]
    if edge == 9:
        ordered = sorted(created_dates)
        created_dates = [ordered[1], ordered[0]] + ordered[2:]
    elif edge % 2 == 0:
        created_dates = sorted(created_dates)
    else:
        created_dates = sorted(created_dates, reverse=True)
    if edge % 3 == 0 and edge != 9:
        set_names = [f"BK_{iso(day)}" for day in created_dates]
    else:
        set_names = rng.shuffle(SET_STEMS)[: len(created_dates)]
    existing = []
    for name, created in zip(set_names, created_dates):
        existing.append({"name": name, "created": iso(created)})
    avoid = {interval, retain, 2023, 2024, 2025, 2026, 2027}
    for item in files:
        item["size_kb"] = pick_size(rng, avoid)
    last_s = iso(last)
    need = copy_need(files, mode, last_s)
    sizes = {item["size_kb"] for item in files}
    if edge == 4:
        free = need
    elif edge == 3:
        free = 0 if need <= 0 else rng.randint(0, need - 1)
        while free in sizes and free > 0:
            free -= 1
    elif edge == 2:
        free = rng.randint(15, 70)
        while free in sizes or free in (interval, retain):
            free += 1
    else:
        free = need + rng.randint(120, 2400)
        while free in sizes or free in (2023, 2024, 2025, 2026, 2027):
            free += 11
    facts = {
        "robot": robot,
        "run_date": iso(run),
        "mode": mode,
        "last_backup_date": last_s,
        "interval_days": interval,
        "free_space_kb": free,
        "retain_count": retain,
        "files": files,
        "existing_sets": existing,
    }
    grouped = edge in GROUPED
    packed = {
        "robot": robot,
        "run": facts["run_date"],
        "cue": "full backup" if mode == "full" else "incremental backup",
        "last": last_s,
        "interval": fmt_num(interval, grouped),
        "free": fmt_num(free, grouped),
        "retain": fmt_num(retain, grouped),
        "unit": "day" if interval == 1 else "days",
        "sunit": "set" if retain == 1 else "sets",
        "files": file_block(files, FILE_STYLE[edge], grouped),
        "sets": set_block(existing, SET_STYLE[edge]),
        "by": PREPARERS[n % len(PREPARERS)],
        "reason": REASONS[edge],
    }
    text = RENDER[edge](packed)
    return {
        "id": f"v-t16516-{n:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": facts,
    }


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", required=True, type=int)
    args = parser.parse_args(argv)
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
