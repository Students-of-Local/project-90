import argparse
import hashlib
import json
import datetime

SAMPLE_NO = 427

MODE_CUES = {
    "full": ["full backup", "full", "copy everything"],
    "incremental": ["incremental backup", "incremental", "changed files only"],
}

VENDORS = [
    {
        "ctrl": "FANUC R-30iB Plus",
        "progs": ["MAIN_WELD.TP", "PALLET_A.TP", "PICK_PLACE.TP", "HOME_POS.TP", "CLEAN_TIP.TP",
                  "SEAM_TRACK.TP", "LOAD_PART.TP", "UNLOAD_PART.TP", "RECOVER.TP", "CHK_GRIP.TP",
                  "DEBURR_01.TP", "SPRAY_A.TP"],
        "params": [("SYSVARS.SV", ["system variables", "parameter"]), ("SYSMACRO.SV", ["system variables", "config"]),
                   ("TOOL_DATA.DT", ["config", "parameter"]), ("FRAME_DATA.DT", ["config", "parameter"]),
                   ("IO_CONFIG.IO", ["config", "parameter"]), ("MASTER_CAL.VR", ["calibration", "parameter"]),
                   ("SERVO_PRM.VR", ["parameter", "system variables"])],
    },
    {
        "ctrl": "ABB IRC5",
        "progs": ["Main.mod", "PickCycle.mod", "PlaceCycle.mod", "HomeRoutine.mod", "WeldSeq.mod",
                  "Palletize.mod", "ErrHandler.mod", "Cleaning.mod", "GripCheck.mod", "Dispense.mod"],
        "params": [("EIO.cfg", ["config", "parameter"]), ("SYS.cfg", ["system variables", "config"]),
                   ("MOC.cfg", ["parameter", "calibration"]), ("PROC.cfg", ["config", "parameter"]),
                   ("SIO.cfg", ["config", "parameter"]), ("CalibData.cfg", ["calibration", "parameter"])],
    },
    {
        "ctrl": "KUKA KR C4",
        "progs": ["weld_main.src", "palletize.src", "home_run.src", "spot_cycle.src", "glue_path.src",
                  "pick_a.src", "pick_b.src", "cell_init.src", "retract.src", "tool_change.src"],
        "params": [("config_sys.dat", ["system variables", "config"]), ("machine_data.dat", ["parameter", "config"]),
                   ("tool_table.dat", ["config", "parameter"]), ("base_table.dat", ["config", "parameter"]),
                   ("calib_axes.dat", ["calibration", "parameter"]), ("safety_cfg.xml", ["config", "parameter"])],
    },
    {
        "ctrl": "Yaskawa YRC1000",
        "progs": ["PICK01.JBI", "PLACE01.JBI", "WELD_A.JBI", "WELD_B.JBI", "HOME.JBI", "STACK_L1.JBI",
                  "STACK_L2.JBI", "CLEAN.JBI", "MASTER_JOB.JBI", "RETURN.JBI"],
        "params": [("TOOL.CND", ["config", "parameter"]), ("USERFRM.CND", ["config", "parameter"]),
                   ("ALL.PRM", ["parameter", "system variables"]), ("IOCONFIG.DAT", ["config", "parameter"]),
                   ("ABSO.DAT", ["calibration", "parameter"]), ("VAR_INIT.DAT", ["system variables", "parameter"])],
    },
    {
        "ctrl": "Universal Robots UR10e",
        "progs": ["pick_station.urp", "palletize.urp", "screw_drive.urp", "home_move.urp", "inspect_cam.urp",
                  "feeder_load.urp", "unload_tray.urp", "cycle_main.urp", "reset_cell.urp", "lube_pass.urp"],
        "params": [("default.installation", ["config", "parameter"]), ("safety.conf", ["config", "parameter"]),
                   ("tcp_offsets.xml", ["config", "calibration"]), ("calibration.xml", ["calibration", "parameter"]),
                   ("io_map.conf", ["config", "parameter"]), ("payload.conf", ["parameter", "config"])],
    },
    {
        "ctrl": "Kawasaki E-series",
        "progs": ["main.as", "pick_a.as", "pick_b.as", "place_a.as", "weld_seq.as", "home.as",
                  "clean_gun.as", "stack.as", "unstack.as", "recover.as"],
        "params": [("robot.cfg", ["config", "parameter"]), ("tool.dat", ["config", "parameter"]),
                   ("zero_cal.dat", ["calibration", "parameter"]), ("ioconf.cfg", ["config", "parameter"]),
                   ("sysvar.dat", ["system variables", "parameter"]), ("work_frames.dat", ["config", "parameter"])],
    },
]

PREFIXES = ["Weld Cell", "Packing Robot", "Palletizer", "Paint Booth", "Deburr Station", "Machine Tending Cell",
            "Press Line Robot", "Kitting Cell", "Glue Cell", "Test Rig", "Line", "Depal Robot", "Screw Station"]
SUFFIX_WORDS = ["East", "West", "North", "A", "B", "C"]
PEOPLE = ["R. Okafor", "M. Lindqvist", "T. Nakamura", "S. Brandt", "A. Vasquez", "J. Mbeki", "P. Novak", "L. Haddad"]
INITIALS = ["JM", "RO", "TN", "SB", "AV", "PN", "LH", "ML"]

REQS = [
    "Create the backup of the robot programs and parameters on this controller. For every file give copy or skip, then the number of programs and the number of parameters copied.",
    "Please create today's backup of the programs and parameters listed here: which files get copied into the backup and which are skipped, with counts for each kind.",
    "Action needed: build the backup set for the robot programs and parameters listed here and report what is copied and what is left out.",
    "Make the backup of this controller's programs and parameters now; I need a file-by-file copy or skip decision and the totals per kind.",
]

LABELS = {
    "file": ["File", "File name", "Name", "Filename"],
    "type": ["Type", "Kind", "Content", "Category"],
    "mod": ["Modified", "Last modified", "Changed", "Last edit"],
    "bk": ["Last backup", "Last backed up", "Last bkp", "Last saved to backup"],
    "size": ["Size KB", "KB", "Size (KB)"],
    "rev": ["Rev", "Ver"],
    "by": ["Edited by", "Owner", "User"],
}

CATS = ["changed", "unchanged", "same", "never", "today_changed", "today_same", "one_day"]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def int(self, k):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], "big") % k

    def pick(self, seq):
        return seq[self.int(len(seq))]

    def shuffle(self, seq):
        seq = list(seq)
        for i in range(len(seq) - 1, 0, -1):
            j = self.int(i + 1)
            seq[i], seq[j] = seq[j], seq[i]
        return seq


def make_robot(r):
    p = r.pick(PREFIXES)
    t = r.int(4)
    if t == 0:
        name = f"{p} {1 + r.int(19)}"
    elif t == 1:
        name = f"{p} {1 + r.int(9)} R{1 + r.int(4)}"
    elif t == 2:
        name = f"{p} {r.pick(SUFFIX_WORDS)}"
    else:
        name = f"{p} {r.pick(SUFFIX_WORDS)}{1 + r.int(6)}"
    c = r.int(6)
    if c == 0:
        name = name.upper()
    elif c == 1:
        name = name.lower()
    return name


def make_dates(r, cat, bd):
    td = datetime.timedelta
    if cat == "changed":
        bk = bd - td(days=3 + r.int(60))
        gap = (bd - bk).days
        mod = bk + td(days=1 + r.int(gap))
    elif cat == "unchanged":
        bk = bd - td(days=1 + r.int(90))
        mod = bk - td(days=1 + r.int(120))
    elif cat == "same":
        bk = bd - td(days=1 + r.int(60))
        mod = bk
    elif cat == "never":
        bk = None
        mod = bd - td(days=r.int(200))
    elif cat == "today_changed":
        bk = bd - td(days=1 + r.int(40))
        mod = bd
    elif cat == "today_same":
        bk = bd
        mod = bd
    else:
        bk = bd - td(days=2 + r.int(50))
        mod = bk + td(days=1)
    return mod.isoformat(), (bk.isoformat() if bk else "never")


def build_files(r, vendor, mode, special, bd):
    n_total = 4 + r.int(8)
    n_par = 1 + r.int(min(4, n_total - 1))
    progs = r.shuffle(vendor["progs"])[:max(1, n_total - n_par)]
    pars = r.shuffle(vendor["params"])[:n_par]
    style = r.int(2)
    items = []
    for nm in progs:
        cue = "program" if style == 0 else r.pick(["program", "job", "routine"])
        items.append({"name": nm, "kind": "program", "cue": cue})
    for nm, cues in pars:
        cue = "parameter" if style == 0 else r.pick(cues)
        items.append({"name": nm, "kind": "parameter", "cue": cue})
    items = r.shuffle(items)
    n = len(items)
    if special == "quiet":
        cats = [r.pick(["unchanged", "same"]) for _ in range(n)]
    elif special == "first":
        cats = ["never"] * n
    else:
        perm = r.shuffle(CATS)
        cats = [perm[i] if i < len(perm) else r.pick(CATS) for i in range(n)]
    big = r.int(3) == 0
    for it, cat in zip(items, cats):
        it["mod"], it["bk"] = make_dates(r, cat, bd)
        it["size"] = 1000 + r.int(60000) if (big and r.int(2) == 0) else 1 + r.int(900)
        it["rev"] = 1 + r.int(30)
        it["by"] = r.pick(INITIALS)
        it["set"] = 1 + r.int(40)
    if r.int(3) == 0:
        items.sort(key=lambda x: x["name"].lower())
    else:
        items = r.shuffle(items)
    return items


def fmt_size(sz, commas):
    return f"{sz:,}" if commas else str(sz)


def render_table(r, files, keys, commas):
    labels = {k: r.pick(LABELS[k]) for k in keys}

    def cell(f, k):
        if k == "file":
            return f["name"]
        if k == "type":
            return f["cue"]
        if k == "mod":
            return f["mod"]
        if k == "bk":
            return f["bk"]
        if k == "size":
            return fmt_size(f["size"], commas)
        if k == "rev":
            return "r" + str(f["rev"])
        return f["by"]

    header = [labels[k] for k in keys]
    rows = [[cell(f, k) for k in keys] for f in files]
    style = r.int(3)
    lines = []
    if style == 0:
        lines.append("| " + " | ".join(header) + " |")
        lines.append("|" + "|".join("---" for _ in keys) + "|")
        for row in rows:
            lines.append("| " + " | ".join(row) + " |")
    elif style == 1:
        widths = [max(len(header[i]), max(len(row[i]) for row in rows)) for i in range(len(keys))]
        lines.append("  ".join(header[i].ljust(widths[i]) for i in range(len(keys))).rstrip())
        lines.append("  ".join("-" * widths[i] for i in range(len(keys))))
        for row in rows:
            lines.append("  ".join(row[i].ljust(widths[i]) for i in range(len(keys))).rstrip())
    else:
        lines.append("\t".join(header))
        for row in rows:
            lines.append("\t".join(row))
    return "\n".join(lines)


def layout_a(r, ctx):
    robot, ctrl, bd, m = ctx["robot"], ctx["ctrl"], ctx["bd"], ctx["m"]
    t = r.int(4)
    metas = []
    if t == 0:
        head = f"{robot} - controller backup worksheet"
        metas.append(f"Controller: {ctrl}")
    elif t == 1:
        head = f"CONTROLLER BACKUP WORKSHEET\nRobot/cell: {robot}"
        metas.append(f"Controller: {ctrl}")
    elif t == 2:
        head = f"Backup worksheet for {robot} ({ctrl})"
    else:
        head = f"Cell: {robot}   Controller: {ctrl}"
    metas.append(r.pick([f"Backup date: {bd}", f"Date of backup: {bd}",
                         f"Backup to be created on {bd}", f"Run date: {bd}"]))
    metas.append(r.pick([f"Job type: {m}", f"Backup mode: {m}", f"Type of backup requested: {m}",
                         f"Requested: {m}"]))
    if r.int(2):
        metas.append(f"Work order WO-{10000 + r.int(80000)}")
    if r.int(2):
        metas.append(f"Requested by {r.pick(PEOPLE)} (maintenance)")
    if r.int(2):
        metas.append(r.pick(["Target: plant file server share", "Target: 32 GB USB stick in the pendant slot",
                             "Target: engineering laptop, backup folder"]))
    metas = r.shuffle(metas)
    keys = ["file", "type", "mod", "bk"]
    noise = r.shuffle(["size", "rev", "by"])[:1 + r.int(2)]
    keys = r.shuffle(keys + noise)
    if r.int(3) > 0:
        keys.remove("file")
        keys.insert(0, "file")
    table = render_table(r, ctx["files"], keys, ctx["commas"])
    parts = [head, "\n".join(metas), "Controller directory (dates are YYYY-MM-DD):", table, r.pick(REQS)]
    return "\n".join(parts)


def file_sentence(r, f, commas):
    p = r.int(3)
    nm, cue, mod, bk = f["name"], f["cue"], f["mod"], f["bk"]
    size = fmt_size(f["size"], commas)
    if p == 0:
        tail = "it has never been backed up." if bk == "never" else f"its last backup was {bk}."
        return f"{nm} is a {cue} file, last modified {mod}; {tail}"
    if p == 1:
        return f"{nm} ({cue}, {size} KB): changed {mod}, last backup: {bk}."
    if bk == "never":
        return f"The {cue} file {nm} has never been backed up and was last edited on {mod}."
    return f"Last backup of the {cue} file {nm} was on {bk}, and it was last edited on {mod}."


def layout_b(r, ctx):
    robot, ctrl, bd, m = ctx["robot"], ctx["ctrl"], ctx["bd"], ctx["m"]
    wo = f"WO-{10000 + r.int(80000)}"
    who = r.pick(PEOPLE)
    t = r.int(3)
    if t == 0:
        intro = (f"{robot} is due for a controller backup. Under work order {wo} I need the backup of its robot "
                 f"programs and parameters created on {bd}; the job type is {m}. The {ctrl} controller directory shows the following.")
    elif t == 1:
        intro = (f"Maintenance note, {ctrl} controller. Robot: {robot}. Backup date {bd}, backup mode {m}. "
                 f"The directory lists the files in this order:")
    else:
        intro = (f"Hi, this is {who}. Before the shift change on {bd} please create the backup for {robot} ({ctrl}). "
                 f"The backup mode for this one is {m}. Directory contents:")
    sents = [file_sentence(r, f, ctx["commas"]) for f in ctx["files"]]
    return intro + " " + " ".join(sents) + "\n\n" + r.pick(REQS)


def doc_title(style, title):
    if style == 0:
        return f"=== {title} ==="
    if style == 1:
        return f"--- {title} ---"
    return f"[{title}]"


def layout_c(r, ctx):
    robot, ctrl, bd, m = ctx["robot"], ctx["ctrl"], ctx["bd"], ctx["m"]
    files = ctx["files"]
    ds = r.int(3)
    wo = f"WO-{10000 + r.int(80000)}"
    asset = r.pick(["Asset", "Robot", "Cell"])
    datel = r.pick(["Backup date", "Date of backup", "Run on"])
    model = r.pick(["Job type", "Backup mode", "Type"])
    mode_in_note = r.int(2) == 1
    ticket = [doc_title(ds, f"Work order {wo}")]
    if r.int(2):
        ticket.append(f"{asset}: {robot}")
        ticket.append(f"Controller: {ctrl}")
    else:
        ticket.append(f"Controller: {ctrl}")
        ticket.append(f"{asset}: {robot}")
    ticket.append(f"{datel}: {bd}")
    if not mode_in_note:
        ticket.append(f"{model}: {m}")
    ticket.append("Requested by: " + r.pick(PEOPLE))
    ticket.append("Task: " + r.pick(REQS))
    docs = ["\n".join(ticket)]
    lf = r.int(3)
    lines = []
    for f in files:
        sz = fmt_size(f["size"], ctx["commas"])
        if lf == 0:
            lines.append(f"{f['name']} | {f['cue']} | modified {f['mod']} | {sz} KB")
        elif lf == 1:
            lines.append(f"{f['name']}  {f['cue']}  changed {f['mod']}  {sz} KB  r{f['rev']}")
        else:
            lines.append(f"{f['mod']}  {f['name']}  ({f['cue']}, {sz} KB)")
    docs.append(doc_title(ds, "Controller directory listing (export)") + "\n" + "\n".join(lines))
    order = list(files)
    if r.int(2):
        order = r.shuffle(order)
    cf = r.int(3)
    clines = []
    for f in order:
        k = f["set"]
        if cf == 0:
            if f["bk"] == "never":
                clines.append(f"{f['name']} - never backed up - no set")
            else:
                clines.append(f"{f['name']} - last backup {f['bk']} - SET-{k:03d}")
        elif cf == 1:
            if f["bk"] == "never":
                clines.append(f"{f['name']}: never (no set)")
            else:
                clines.append(f"{f['name']}: {f['bk']} (set SET-{k:03d})")
        else:
            if f["bk"] == "never":
                clines.append(f"{f['name']}  never  -  {f['by']}")
            else:
                clines.append(f"{f['name']}  {f['bk']}  SET-{k:03d}  {f['by']}")
    docs.append(doc_title(ds, "Backup catalog extract (latest copy of each file)") + "\n" + "\n".join(clines))
    if mode_in_note:
        note = r.pick([f"Technician note: the job type for today is {m}. Bring a USB stick.",
                       f"Shift note from {r.pick(PEOPLE)}: backup mode agreed with production is {m}."])
        docs.append(doc_title(ds, "Technician note") + "\n" + note)
    return "\n\n".join(docs)


def make_row(seed, n, per_task):
    r = R(seed, n)
    g = seed * per_task + n
    mode = "full" if g % 5 in (1, 3) else "incremental"
    layout = g % 3
    special = None
    if mode == "incremental" and g % 11 == 4:
        special = "quiet"
    elif g % 11 == 7:
        special = "first"
    vendor = r.pick(VENDORS)
    robot = make_robot(r)
    bd = datetime.date(2023, 1, 5) + datetime.timedelta(days=r.int(1100))
    files = build_files(r, vendor, mode, special, bd)
    m = r.pick(MODE_CUES[mode])
    ctx = {"robot": robot, "ctrl": vendor["ctrl"], "bd": bd.isoformat(), "m": m, "files": files,
           "commas": r.int(2) == 1}
    if layout == 0:
        text = layout_a(r, ctx)
    elif layout == 1:
        text = layout_b(r, ctx)
    else:
        text = layout_c(r, ctx)
    facts = {
        "robot_name": robot,
        "backup_date": bd.isoformat(),
        "backup_mode": mode,
        "files": [{"file_name": f["name"], "kind": f["kind"], "last_modified": f["mod"],
                   "last_backup": f["bk"]} for f in files],
    }
    return {"id": f"d-s{seed}-t{SAMPLE_NO}-{n:02d}", "sample_no": SAMPLE_NO, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        row = make_row(a.seed, n, a.per_task)
        key = " ".join(row["input"].lower().split())
        if key in seen:
            row["input"] += "\nRef: run " + str(n)
        seen.add(key)
        print(json.dumps(row))


if __name__ == "__main__":
    main()
