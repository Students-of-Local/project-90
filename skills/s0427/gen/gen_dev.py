import argparse
import datetime
import hashlib
import json
import sys

PROG_EXT = ["TP", "LS", "PRG"]
PARAM_EXT = ["SV", "VR", "IO", "CFG"]
OTHER_EXT = ["LOG", "TXT", "PDF", "PNG"]

PROG_STEMS = ["SEAM_A1", "SEAM_A2", "PALLET_MAIN", "PICK_01", "PLACE_02", "WELD_ST3", "HOME_RET",
              "MAIN", "DEBURR_L", "PAINT_C4", "TOOLCHG", "CALIB_RUN", "LOAD_PART", "UNLOAD",
              "SPOT_12", "DISPENSE_B", "RACK_SCAN", "CLEAN_TIP", "LIFT_DOOR", "STACK_LAYER"]
PARAM_STEMS = ["SYSVARS", "DIN_MAP", "ZERO_POS", "CAM_CAL", "TCP_FRAMES", "UFRAME", "IO_CFG",
               "SERVO_TUNE", "PAYLOAD", "SOFTLIM", "SYSMACRO", "TOOLDATA", "DOUT_MAP", "JOINT_OFFS"]
OTHER_STEMS = ["ERR_HIST", "NOTES", "alarm", "DIAG", "TPSCREEN", "SHIFT_NOTES", "cell_photo", "RUNLOG",
               "MOTION_TRACE", "readme"]
ROBOT_PREFIX = ["Weld Cell", "Palletizer", "Paint Booth", "Press Line", "Pick Station", "Deburr Cell",
                "Machine Tending", "Dispense Cell", "Packing Cell", "Sealer Line"]
NOTES = [
    "Backup medium is the engineering NAS share.",
    "Requested by the commissioning engineer after the last program tweak.",
    "Cell is idle while the backup runs.",
    "Controller was left in teach-pendant mode during the copy.",
    "Please record the result in the maintenance log.",
    "Production resumes after the shift change.",
    "Keep the controller storage listing with the backup record.",
]


class Rng:
    def __init__(self, key):
        self.key = key
        self.c = 0

    def n(self, m):
        d = hashlib.sha256(f"{self.key}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], "big") % m

    def ri(self, a, b):
        return a + self.n(b - a + 1)

    def pick(self, seq):
        return seq[self.n(len(seq))]

    def shuffle(self, seq):
        s = list(seq)
        for i in range(len(s) - 1, 0, -1):
            j = self.n(i + 1)
            s[i], s[j] = s[j], s[i]
        return s


def num(n, comma):
    return f"{n:,}" if comma and n >= 1000 else str(n)


def category(name):
    if "." not in name:
        return "other"
    ext = name.rsplit(".", 1)[1].upper()
    if ext in PROG_EXT:
        return "program"
    if ext in PARAM_EXT:
        return "parameter"
    return "other"


def iso(d):
    return d.isoformat()


def make_files(rng, last, run):
    nprog = rng.ri(2, 5)
    npar = rng.ri(1, 4)
    noth = rng.ri(1, 3) if rng.n(5) else 0
    used = set()
    items = []
    span = (run - last).days
    for group, count in (("program", nprog), ("parameter", npar), ("other", noth)):
        for _ in range(count):
            name = None
            for _t in range(60):
                if group == "program":
                    cand = rng.pick(PROG_STEMS) + "." + rng.pick(PROG_EXT)
                elif group == "parameter":
                    cand = rng.pick(PARAM_STEMS) + "." + rng.pick(PARAM_EXT)
                else:
                    st = rng.pick(OTHER_STEMS)
                    cand = st if st == "readme" else st + "." + rng.pick(OTHER_EXT)
                    if st == "readme" and rng.n(2):
                        cand = "README"
                if rng.n(4) == 0 and cand != "README":
                    cand = cand.lower() if rng.n(2) else cand
                if cand not in used:
                    name = cand
                    break
            if name is None:
                continue
            used.add(name)
            if group == "program":
                size = rng.ri(18, 1900)
            elif group == "parameter":
                size = rng.ri(6, 900)
            else:
                size = rng.ri(2, 6000)
            b = rng.n(10)
            if b < 5:
                mod = last - datetime.timedelta(days=rng.ri(1, 150))
            elif b < 7:
                mod = last
            else:
                mod = last + datetime.timedelta(days=rng.ri(1, span))
            items.append({"name": name, "size_kb": size, "modified": iso(mod)})
    return rng.shuffle(items)


def make_sets(rng, last, robot):
    n = rng.ri(0, 6)
    if n == 0:
        return []
    dates = []
    d = last if rng.n(10) < 7 else last - datetime.timedelta(days=rng.ri(2, 9))
    for _ in range(n):
        dates.append(d)
        d = d - datetime.timedelta(days=rng.ri(3, 30))
    dates.reverse()
    style = rng.n(4)
    sets = []
    for k, dd in enumerate(dates):
        if style == 0:
            nm = "BK_" + iso(dd)
        elif style == 1:
            nm = "ARC_" + chr(65 + k)
        elif style == 2:
            nm = f"BKP_SET{k + 1:02d}"
        else:
            nm = "backup-" + iso(dd)
        sets.append({"name": nm, "created": iso(dd)})
    if rng.n(4) == 0:
        sets = rng.shuffle(sets)
    return sets


def render_table(header, rows, style):
    if style == "pipe":
        return [" | ".join(header)] + [" | ".join(r) for r in rows]
    if style == "tab":
        return ["\t".join(header)] + ["\t".join(r) for r in rows]
    allr = [header] + rows
    w = [max(len(r[c]) for r in allr) for c in range(len(header))]
    return ["  ".join(r[c].ljust(w[c]) for c in range(len(header))).rstrip() for r in allr]


def file_table(rng, files, comma, style, with_attr):
    cols = rng.shuffle(["name", "size", "modified"])
    hdr = {"name": rng.pick(["File", "Name", "Filename"]),
           "size": rng.pick(["Size KB", "KB", "Size (KB)"]),
           "modified": rng.pick(["Modified", "Last modified", "Changed"])}
    if with_attr:
        pos = rng.n(4)
        cols.insert(pos, "attr")
        hdr["attr"] = "Attr"
    rows = []
    for f in files:
        cell = {"name": f["name"], "size": num(f["size_kb"], comma), "modified": f["modified"],
                "attr": rng.pick(["RW", "RO", "A"])}
        rows.append([cell[c] for c in cols])
    return render_table([hdr[c] for c in cols], rows, style)


def set_table(rng, sets, style):
    cols = rng.shuffle(["name", "created"])
    hdr = {"name": rng.pick(["Set", "Backup set", "Name"]),
           "created": rng.pick(["Created", "Date created"])}
    rows = [[{"name": s["name"], "created": s["created"]}[c] for c in cols] for s in sets]
    return render_table([hdr[c] for c in cols], rows, style)


def req_fields(f, rng, comma):
    items = []
    items.append((rng.pick(["Run date", "Backup date", "Date of run", "Today's date"]), f["run_date"]))
    items.append((rng.pick(["Backup type", "Mode requested", "Type"]), f"{f['mode']} backup"))
    items.append((rng.pick(["Last backup", "Previous backup", "Last successful backup"]), f["last_backup_date"]))
    iv = f["interval_days"]
    items.append(rng.pick([("Schedule", f"every {iv} days"), ("Interval (days)", str(iv)),
                           ("Backup interval", f"{iv} days")]))
    fr = num(f["free_space_kb"], comma)
    items.append(rng.pick([("Free on destination", f"{fr} KB"), ("Space available (KB)", fr),
                           ("Destination free space", f"{fr} kilobytes")]))
    r = f["retain_count"]
    items.append(rng.pick([("Retain (sets, new one included)", str(r)),
                           ("Keep", f"{r} sets in total once today's set exists"),
                           ("Retention", f"{r} sets total, counting the new set")]))
    return rng.shuffle(items)


def layout_a(f, rng, comma, robot_first, t):
    L = []
    if robot_first:
        L.append(f"{f['robot']} - robot program and parameter backup request")
    else:
        L.append(f"ROBOT BACKUP REQUEST  |  Cell: {f['robot']}  |  Ticket BKP-{t}")
    L.append(f"Controller RC-{rng.ri(100, 999)}  firmware {rng.ri(7, 9)}.{rng.ri(0, 40)}")
    L.append("-" * 40)
    L.append("REQUEST")
    fields = req_fields(f, rng, comma)
    if rng.n(2):
        w = max(len(a) for a, _ in fields)
        L += [f"{a.ljust(w)} : {b}" for a, b in fields]
    else:
        L += [f"{a}: {b}" for a, b in fields]
    L.append("")
    L.append("CONTROLLER FILE LIST")
    L += file_table(rng, f["files"], comma, rng.pick(["pipe", "space", "tab"]), rng.n(2) == 0)
    L.append("")
    L.append("BACKUP DESTINATION CONTENTS")
    if f["existing_sets"]:
        L += set_table(rng, f["existing_sets"], rng.pick(["pipe", "space"]))
    else:
        L.append("(no backup sets stored yet)")
    L.append("")
    L.append("Note: " + rng.pick(NOTES))
    return "\n".join(L)


def layout_b(f, rng, comma, robot_first, t):
    robot, run = f["robot"], f["run_date"]
    if robot_first:
        op = rng.pick([f"{robot} needs its robot programs and parameters backed up on {run}.",
                       f"{robot}: backup request for the run on {run}."])
    else:
        op = rng.pick([f"Ticket BKP-{t}: please back up the programs and parameters of the robot named {robot}, run date {run}.",
                       f"Backup request from the commissioning team for cell {robot}; the run date is {run}."])
    art = "an" if f["mode"] == "incremental" else "a"
    s_mode = rng.pick([f"The requested job is {art} {f['mode']} backup.",
                       f"Please run {art} {f['mode']} backup this time.",
                       f"Operations asked for {art} {f['mode']} backup."])
    iv = f["interval_days"]
    s_last = rng.pick([f"The previous backup was taken on {f['last_backup_date']}, and they are scheduled every {iv} days.",
                       f"Last backup: {f['last_backup_date']}; the interval between backups is {iv} days."])
    fr = num(f["free_space_kb"], comma)
    s_free = rng.pick([f"The destination share has {fr} KB free.",
                       f"Free space on the backup destination is {fr} KB.",
                       f"The volume reports {fr} kilobytes available."])
    r = f["retain_count"]
    s_ret = rng.pick([f"Policy is to retain {r} backup sets in total after today's set is created (the new set counts).",
                      f"Keep {r} sets in total once the new one is stored."])
    mid = rng.shuffle([s_mode, s_last, s_free, s_ret])
    sty = rng.n(2)
    items = []
    for x in f["files"]:
        s = num(x["size_kb"], comma)
        if sty:
            items.append(f"{x['name']} ({s} KB, modified {x['modified']})")
        else:
            items.append(f"{x['name']}, {s} KB, last changed {x['modified']}")
    s_files = "The controller directory lists: " + "; ".join(items) + "."
    if f["existing_sets"]:
        s_sets = "Backup sets already stored: " + "; ".join(
            f"{s['name']} (created {s['created']})" for s in f["existing_sets"]) + "."
    else:
        s_sets = "No backup sets are stored on the destination yet."
    tail = [s_files, s_sets] if rng.n(2) else [s_sets, s_files]
    p1 = " ".join([op] + mid)
    p2 = " ".join(tail + [rng.pick(NOTES)])
    return p1 + "\n\n" + p2


def layout_c(f, rng, comma, robot_first, t):
    robot = f["robot"]
    head = f"{robot} / backup packet" if robot_first else "BACKUP PACKET"
    docs = []
    tk = [f"TICKET BKP-{t}"]
    if not robot_first:
        tk.append(f"Asset: {robot}")
    tk.append(f"{rng.pick(['Run date', 'Scheduled for', 'Execute on'])}: {f['run_date']}")
    tk.append(f"{rng.pick(['Job', 'Requested job', 'Type'])}: {f['mode']} backup of robot programs and parameters")
    r = f["retain_count"]
    tk.append(rng.pick([f"Retention: keep {r} sets in total including the new one",
                        f"Sets to keep after this run (new set counts): {r}"]))
    tk.append(rng.pick(NOTES))
    docs.append(("Maintenance ticket", tk))
    ls = [f"Directory of controller storage MD:  (RC-{rng.ri(100, 999)})"]
    ls += file_table(rng, f["files"], comma, rng.pick(["space", "tab"]), rng.n(2) == 0)
    docs.append(("Controller directory dump", ls))
    iv = f["interval_days"]
    sc = [rng.pick([f"Last backup completed: {f['last_backup_date']}",
                    f"Previous backup date: {f['last_backup_date']}"]),
          rng.pick([f"Backup cadence: every {iv} days", f"Interval (days): {iv}"]),
          "Owner: controls engineering"]
    docs.append(("Backup schedule sheet", sc))
    fr = num(f["free_space_kb"], comma)
    ds = [rng.pick([f"Volume free: {fr} KB", f"Available space (KB): {fr}", f"Free space: {fr} kilobytes"])]
    if f["existing_sets"]:
        ds += set_table(rng, f["existing_sets"], rng.pick(["pipe", "space"]))
    else:
        ds.append("No backup sets on this volume.")
    docs.append(("Destination share status", ds))
    rest = rng.shuffle(docs[1:])
    docs = [docs[0]] + rest
    out = [head, ""]
    for k, (title, body) in enumerate(docs, 1):
        out.append(f"--- DOC {k}: {title} ---")
        out += body
        out.append("")
    return "\n".join(out).rstrip()


def build(seed, i):
    rng = Rng(f"{seed}-427-{i}")
    mode = "incremental" if (i + seed) % 2 == 0 else "full"
    run = datetime.date(2024, 1, 1) + datetime.timedelta(days=rng.ri(0, 900))
    last = run - datetime.timedelta(days=rng.ri(3, 40))
    p = rng.pick(ROBOT_PREFIX)
    k = rng.n(3)
    if k == 0:
        robot = f"{p} {rng.ri(1, 12)}"
    elif k == 1:
        robot = f"{p} {rng.ri(1, 12)} R{rng.ri(1, 4)}"
    else:
        robot = f"{p} {chr(65 + rng.n(6))}{rng.ri(1, 9)}"
    files = make_files(rng, last, run)
    sets = make_sets(rng, last, robot)
    total = 0
    lastiso = iso(last)
    for x in files:
        if category(x["name"]) == "other":
            continue
        if mode == "full" or x["modified"] > lastiso:
            total += x["size_kb"]
    scen = (i + 2 * seed) % 5
    if total == 0:
        free = rng.ri(300, 5000)
    elif scen == 0:
        free = total + rng.ri(50, 3000)
    elif scen == 1:
        free = total
    elif scen == 2:
        free = total - 1
    elif scen == 3:
        free = total * rng.ri(30, 80) // 100
    else:
        free = total + 1
    facts = {
        "robot": robot,
        "run_date": iso(run),
        "mode": mode,
        "last_backup_date": lastiso,
        "interval_days": rng.pick([7, 10, 14, 21, 28, 30]),
        "free_space_kb": free,
        "retain_count": rng.ri(1, 6),
        "files": files,
        "existing_sets": sets,
    }
    comma = rng.n(2) == 0
    robot_first = rng.n(2) == 0
    t = rng.ri(1000, 9999)
    layout = (i // 2 + seed) % 3
    if layout == 0:
        text = layout_a(facts, rng, comma, robot_first, t)
    elif layout == 1:
        text = layout_b(facts, rng, comma, robot_first, t)
    else:
        text = layout_c(facts, rng, comma, robot_first, t)
    return {"id": f"d-s{seed}-t427-{i:02d}", "sample_no": 427, "input": text, "facts": facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--per-task", type=int, default=10)
    a = ap.parse_args()
    for i in range(a.per_task):
        sys.stdout.write(json.dumps(build(a.seed, i)) + "\n")


if __name__ == "__main__":
    main()
