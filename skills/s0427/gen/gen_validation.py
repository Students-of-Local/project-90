"""Blind validation rows for robot program and parameter back-ups."""

import argparse
import hashlib
import json

SAMPLE_NO = 427

CELLS = [
    "Cell Alpha 3",
    "Cell Bravo 1",
    "Cell Cedar 6",
    "Cell Delta 2",
    "Cell Echo 8",
    "Cell Flint 5",
    "Cell Grove 9",
    "Cell Harbor 4",
    "Cell Inlet 7",
    "Cell Juniper 3",
    "Cell Kestrel 2",
    "Cell Lark 6",
    "Cell Maple 1",
    "Cell North 5",
    "Cell Oak 8",
    "Cell Pine 4",
]

PROGS = [
    "WELD_SEQ_04.PRG",
    "PICK_TRAY_A.PRG",
    "SEAL_PATH_2.PRG",
    "PAL_LAYER_B.PRG",
    "DEBURR_ARM.PRG",
    "GLUE_BEAD_C.PRG",
    "STUD_LINE.PRG",
    "RIVET_ROW.PRG",
    "PAINT_SWEEP.PRG",
    "CUT_PROFILE.PRG",
    "NEST_PART.PRG",
    "CLAMP_OPEN.PRG",
]

PARAMS = [
    "TOOL_OFFSET.DAT",
    "AXIS_GAIN.VAR",
    "SERVO_LIM.CFG",
    "USER_FRAME.DAT",
    "PAYLOAD_SET.CFG",
    "SPEED_CAP.VAR",
    "ZONE_LIMIT.DAT",
    "HOME_POS.VAR",
    "FORCE_CAL.CFG",
    "TORQUE_MAX.DAT",
    "SOFT_STOP.VAR",
    "GEAR_RATIO.CFG",
]

VERSIONS = [
    "v1.0",
    "v1.4",
    "v2.1",
    "v2.6",
    "v3.0",
    "v3.3",
    "v4.2",
    "v5.0",
    "v6.7",
    "v7.5",
    "v8.1",
    "v9.0",
    "v10",
    "v10.2",
    "v12.4",
    "v2.10",
    "v11.0",
    "v4.8",
]

DESTS = [
    "/srv/bk/alpha3",
    "/srv/bk/bravo1",
    "/mnt/archive/cedar",
    "/mnt/archive/delta",
    "/backup/robot/echo",
    "/backup/robot/flint",
    "/opt/cellstore/grove",
    "/opt/cellstore/harbor",
    "/data/retain/inlet",
    "/data/retain/juniper",
    "/srv/img/night/kestrel",
    "/srv/img/night/lark",
    "/var/robot/maple",
    "/var/robot/north",
    "/media/rack/shift-c",
    "/media/rack/shift-d",
]

MARKS = [
    "aleph",
    "birch",
    "cobalt",
    "daisy",
    "ember",
    "fjord",
    "granite",
    "hazel",
    "ivory",
    "jasper",
]


def draw_int(seed, n):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return int.from_bytes(digest[:8], "big")


class Draw:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def bits(self):
        value = draw_int(self.seed, self.n)
        self.n += 1
        return value

    def pick(self, seq):
        return seq[self.bits() % len(seq)]

    def pick_k(self, seq, k):
        pool = list(seq)
        chosen = []
        for _ in range(k):
            chosen.append(pool.pop(self.bits() % len(pool)))
        return chosen


def clashes(a, b):
    return a.startswith(b) or b.startswith(a)


def repair_seq(vals, pool):
    extended = list(pool) + [f"build{k}" for k in range(100, 140)]
    fixed = []
    for val in vals:
        if any(clashes(val, prev) for prev in fixed):
            for cand in extended:
                if all(not clashes(cand, prev) for prev in fixed):
                    val = cand
                    break
        fixed.append(val)
    return fixed


def fresh_size(draw):
    n = draw.bits()
    whole = 1 + n % 800
    if (n // 800) % 2:
        return whole + 0.5
    return whole


def choose_size(draw, slot, j):
    if slot == 0 and j == 0:
        return 0.5
    if slot == 2 and j == 0:
        return 2 + draw.bits() % 400
    if slot == 8 and j == 0:
        return 1000.5 + (draw.bits() % 90) * 100
    return fresh_size(draw)


def fmt_size(num, commas):
    if isinstance(num, float):
        body = f"{num:.1f}"
    else:
        body = str(num)
    if not commas:
        return body
    whole, _dot, frac = body.partition(".")
    grouped = f"{int(whole):,}"
    if frac:
        return grouped + "." + frac
    return grouped


def build_items(draw, pattern, row_i):
    slot = row_i % 10
    n_prog = 0
    for kind, _checksum, _cue, _check in pattern:
        if kind == "program":
            n_prog += 1
    n_param = len(pattern) - n_prog
    prog_names = repair_seq(draw.pick_k(PROGS, n_prog), PROGS)
    param_names = repair_seq(draw.pick_k(PARAMS, n_param), PARAMS)
    versions = draw.pick_k(VERSIONS, len(pattern))
    if slot == 3 and versions:
        versions[0] = "v10"
    elif slot == 6 and versions:
        versions[0] = "v2.10"
    versions = repair_seq(versions, VERSIONS)
    dests = repair_seq(draw.pick_k(DESTS, len(pattern)), DESTS)
    pi = 0
    qi = 0
    items = []
    used = set()
    for j, (kind, checksum, kind_cue, check_cue) in enumerate(pattern):
        size = choose_size(draw, slot, j)
        spins = 0
        while size in used and spins < 8:
            size = fresh_size(draw)
            spins += 1
        if size in used:
            size = int(max(used)) + 2 + j
        if isinstance(size, float) and size.is_integer():
            size = int(size)
        used.add(size)
        if kind == "program":
            name = prog_names[pi]
            pi += 1
        else:
            name = param_names[qi]
            qi += 1
        items.append(
            {
                "item_name": name,
                "kind": kind,
                "version": versions[j],
                "size_kb": size,
                "checksum_ok": checksum,
                "destination": dests[j],
                "kind_cue": kind_cue,
                "check_cue": check_cue,
                "size_text": fmt_size(size, slot == 8 and j == 0),
            }
        )
    return items


def public_item(it):
    return {
        "item_name": it["item_name"],
        "kind": it["kind"],
        "version": it["version"],
        "size_kb": it["size_kb"],
        "checksum_ok": it["checksum_ok"],
        "destination": it["destination"],
    }


def join_lines(rows):
    return chr(10).join(rows)


def mark_for(i):
    word = MARKS[i % len(MARKS)]
    lap = i // len(MARKS)
    if lap == 0:
        return word
    return word + "-" + ("q" * lap)


def t_night(cell, items, mark):
    it = items[0]
    return join_lines(
        [
            "NORTH SHOP NIGHT ARCHIVE TICKET",
            f"Job code {mark} opened 4 December 2026 for the weekend power-down.",
            "Create a back-up of a robot program and leave the controller in teach.",
            f"Pendant header: {cell}",
            f"Directory line lists {it['item_name']} under class {it['kind_cue']}",
            f"Revision tag on that line is {it['version']}",
            f"Length shown is {it['size_text']} KB",
            f"Controller check reads {it['check_cue']}",
            f"Night media path is {it['destination']}",
            "Copy that program to the media path and hang the ticket on the cell door.",
        ]
    )


def t_memo(cell, items, mark):
    it = items[0]
    return join_lines(
        [
            "SERVO FREEZE MEMO",
            f"To the night mechanic for job code {mark}",
            "Create a back-up of the parameter set before anyone changes the gain.",
            f"Revision {it['version']} is the one currently loaded and the directory length is {it['size_text']} KB",
            f"The check column already reads {it['check_cue']}",
            f"Place the copy at {it['destination']}",
            f"The parameter file sitting on the servo page is {it['item_name']}",
            f"The nameplate on this robot cell is {cell}",
            "Hold the gain change until that back-up is on the path.",
        ]
    )


def t_quarantine(cell, items, mark):
    it = items[0]
    return join_lines(
        [
            "QUARANTINE COPY CARD",
            f"Job code {mark} flags a file the checker rejected and the back-up is still required.",
            "Create a back-up onto the quarantine shelf and do not load it back into the robot.",
            f"Class on the card is {it['kind_cue']}",
            f"File printed on the card: {it['item_name']}",
            f"Length printed beside it: {it['size_text']} KB",
            f"Revision printed beside it: {it['version']}",
            f"Nameplate: {cell}",
            f"Shelf path: {it['destination']}",
            f"The status strip says {it['check_cue']}",
            "Sleeve the media and leave the card in the hold bin.",
        ]
    )


def t_board(cell, items, mark):
    it = items[0]
    return join_lines(
        [
            "BOARD SWAP SHEET",
            f"Job code {mark}",
            "Create a back-up before the servo board leaves the rack.",
            f"Stamp on the sheet: {it['check_cue']}",
            f"Length in the file window: {it['size_text']} KB",
            f"Revision stamped on the sheet: {it['version']}",
            f"Copy target: {it['destination']}",
            f"The file is the {it['kind_cue']} named {it['item_name']}",
            f"Rack nameplate: {cell}",
            "The board stays in the crib until the copy is confirmed and the sheet is signed by the maintenance lead.",
        ]
    )


def t_register(cell, items, mark):
    a, b = items
    return join_lines(
        [
            "FIXTURE CHANGE REGISTER",
            f"Job code {mark}",
            "Create back-ups of the robot program and the param file before the fixture swap.",
            f"Cover nameplate: {cell}",
            "This register prints the media path first and the file name last.",
            f"{a['destination']} | {a['check_cue']} | {a['size_text']} KB | {a['version']} | {a['kind_cue']} | {a['item_name']}",
            f"{b['destination']} | {b['check_cue']} | {b['size_text']} KB | {b['version']} | {b['kind_cue']} | {b['item_name']}",
            "Copy each row to its own path and the program row and the param row are both required tonight.",
        ]
    )


def t_linemove(cell, items, mark):
    a, b = items
    return join_lines(
        [
            "LINE MOVE PACKET",
            f"Job code {mark}",
            "Create a back-up of each file before the cabinet is unbolted for the skid line move.",
            f"Cabinet nameplate: {cell}",
            "The later file is written up first.",
            f"File {b['item_name']} classified as {b['kind_cue']} at revision {b['version']} with length {b['size_text']} KB and status {b['check_cue']} is copied to {b['destination']}",
            f"File {a['item_name']} classified as {a['kind_cue']} at revision {a['version']} with length {a['size_text']} KB and status {a['check_cue']} is copied to {a['destination']}",
            "Copy both files and a failed check does not drop a file from the back-up.",
        ]
    )


def t_dump(cell, items, mark):
    a, b = items
    return join_lines(
        [
            "PENDANT DUMP",
            f"Retained for the archive clerk under job code {mark}",
            "Create a back-up of every entry in this dump before the pendant is powered down.",
            f"Header line reads {cell}",
            "Codebook note. class is how the clerk labels the sleeve and status is the controller check and path is where the copy is written.",
            "entry A",
            f"file {a['item_name']}",
            f"revision {a['version']}",
            f"length {a['size_text']} KB",
            f"status {a['check_cue']}",
            f"class {a['kind_cue']}",
            f"path {a['destination']}",
            "entry B",
            f"file {b['item_name']}",
            f"revision {b['version']}",
            f"length {b['size_text']} KB",
            f"status {b['check_cue']}",
            f"class {b['kind_cue']}",
            f"path {b['destination']}",
            "The clerk writes a back-up per entry and stores this dump with the media.",
        ]
    )


def t_burn(cell, items, mark):
    rows = [
        "OPTICAL MEDIA BURN LIST",
        f"Job code {mark}",
        "Create back-ups of the robot programs and the parameter file before the disk is sealed.",
        f"Cabinet nameplate: {cell}",
        "The staged rows below are the files for the disk.",
        "file | class | revision | length | status | path",
    ]
    for it in items:
        rows.append(
            f"{it['item_name']} | {it['kind_cue']} | {it['version']} | {it['size_text']} KB | {it['check_cue']} | {it['destination']}"
        )
    rows.append("Seal the disk only after every slot has been copied and sign the sleeve.")
    return join_lines(rows)


def t_array(cell, items, mark):
    it = items[0]
    return join_lines(
        [
            "ARRAY IMAGE SLIP",
            f"Job code {mark}",
            "Create a back-up of this robot program onto the array because the image is too large for a thumb drive.",
            f"Door stencil: {cell}",
            f"File on the sleeve: {it['item_name']}",
            f"Header revision {it['version']}",
            f"Directory figure {it['size_text']} KB",
            f"Array check {it['check_cue']}",
            f"Array path {it['destination']}",
            "After the copy write this slip on the array sleeve and return the pendant to the operator.",
        ]
    )


def t_torque(cell, items, mark):
    a, b = items
    return join_lines(
        [
            "TORQUE PASS SHEET",
            f"Job code {mark}",
            "Create back-ups of these parameters before the torque pass starts.",
            f"Nameplate: {cell}",
            f"Left copy path {a['destination']}",
            f"Left controller {a['check_cue']}",
            f"Left length {a['size_text']} KB",
            f"Left revision {a['version']}",
            f"Left class {a['kind_cue']}",
            f"Left file {a['item_name']}",
            f"Right copy path {b['destination']}",
            f"Right controller {b['check_cue']}",
            f"Right length {b['size_text']} KB",
            f"Right revision {b['version']}",
            f"Right class {b['kind_cue']}",
            f"Right file {b['item_name']}",
            "Both sleeves are required and a bad check on one sleeve does not cancel its back-up.",
        ]
    )


CASES = [
    ([("program", "yes", "program", "checksum ok")], t_night),
    ([("parameter", "yes", "parameter", "verified")], t_memo),
    ([("program", "no", "prg", "checksum mismatch")], t_quarantine),
    ([("parameter", "no", "config", "checksum mismatch")], t_board),
    (
        [
            ("program", "yes", "program", "checksum ok"),
            ("parameter", "yes", "param", "verified"),
        ],
        t_register,
    ),
    (
        [
            ("program", "no", "prg", "checksum mismatch"),
            ("parameter", "yes", "parameter", "checksum ok"),
        ],
        t_linemove,
    ),
    (
        [
            ("parameter", "no", "config", "checksum mismatch"),
            ("program", "yes", "program", "verified"),
        ],
        t_dump,
    ),
    (
        [
            ("program", "yes", "program", "checksum ok"),
            ("parameter", "no", "parameter", "checksum mismatch"),
            ("program", "no", "prg", "checksum mismatch"),
        ],
        t_burn,
    ),
    ([("program", "yes", "program", "checksum ok")], t_array),
    (
        [
            ("parameter", "yes", "param", "verified"),
            ("parameter", "no", "parameter", "checksum mismatch"),
        ],
        t_torque,
    ),
]


def make_row(draw, i):
    pattern, render = CASES[i % len(CASES)]
    cell = draw.pick(CELLS)
    items = build_items(draw, pattern, i)
    text = render(cell, items, mark_for(i)) + chr(10)
    return {
        "id": f"v-t427-{i:02d}",
        "sample_no": SAMPLE_NO,
        "input": text,
        "facts": {"robot_name": cell, "items": [public_item(it) for it in items]},
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()
    draw = Draw(args.seed)
    for i in range(args.per_task):
        print(json.dumps(make_row(draw, i), ensure_ascii=True))


if __name__ == "__main__":
    main()
