import argparse
import hashlib
import json
import sys

ROBOTS = ["Cell Alpha 3", "Cell Beta 7", "Weld Line 2", "Pack Station 5", "Paint Cell 1", "Pick Unit 9"]
PROG_NAMES = ["WELD_SEQ_04.PRG", "PICK_TRAY.PRG", "PAINT_PATH_2.PRG", "HOME_RTN.PRG", "PALLET_LOAD.PRG", "SEAM_TRACK.PRG"]
PARAM_NAMES = ["SERVO_CFG.PAR", "TOOL_OFS.PAR", "SPEED_LIM.PAR", "ZONE_SET.PAR", "IO_MAP.PAR", "BRAKE_TUNE.PAR"]
DESTS = ["/srv/bk/alpha3", "/srv/bk/beta7", "/mnt/backup/weld2", "/srv/bk/pack5", "/mnt/backup/paint1", "/srv/bk/pick9"]
VERSIONS = ["v1.0", "v2.1", "v3.0", "v2.4", "r7", "v0.9"]


def pick(seed, n, tag, options):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return options[int(h[:8], 16) % len(options)]


def num(seed, n, tag, lo, hi):
    h = hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest()
    return lo + int(h[:8], 16) % (hi - lo + 1)


def make_items(seed, n):
    count = 2 + num(seed, n, "cnt", 0, 2)
    items = []
    used = set()
    for i in range(count):
        kind = "program" if num(seed, n, f"k{i}", 0, 1) == 0 else "parameter"
        pool = PROG_NAMES if kind == "program" else PARAM_NAMES
        name = pick(seed, n, f"name{i}", pool)
        if name in used:
            name = name.replace(".", f"_{i}.")
        used.add(name)
        items.append({
            "item_name": name,
            "kind": kind,
            "version": pick(seed, n, f"ver{i}", VERSIONS),
            "size_kb": round(num(seed, n, f"sz{i}", 10, 900) / 10, 1),
            "checksum_ok": "yes" if num(seed, n, f"ck{i}", 0, 2) != 0 else "no",
            "destination": pick(seed, n, f"dst{i}", DESTS),
        })
    return items


KIND_PHRASE = {"program": ["program", "prg"], "parameter": ["parameter", "param", "config"]}
CK_PHRASE = {"yes": ["checksum ok", "verified"], "no": ["checksum mismatch", "unverified"]}


def render(seed, n, robot, items):
    style = num(seed, n, "style", 0, 2)
    lines = []
    if style == 0:
        lines.append(f"Backup log for {robot}")
        for i, it in enumerate(items):
            kp = KIND_PHRASE[it["kind"]][i % 2]
            cp = CK_PHRASE[it["checksum_ok"]][i % 2]
            lines.append(f"| {it['item_name']} | {kp} | {it['version']} | {it['size_kb']} KB | {cp} | {it['destination']} |")
    elif style == 1:
        parts = [f"The backup log for {robot} lists {len(items)} entries."]
        for i, it in enumerate(items):
            kp = KIND_PHRASE[it["kind"]][i % 2]
            cp = CK_PHRASE[it["checksum_ok"]][i % 2]
            size = f"{it['size_kb']} kilobytes"
            parts.append(f"Item {i + 1} is {it['item_name']}, a {kp} at version {it['version']}, size {size}, {cp}, sent to {it['destination']}.")
        lines.append(" ".join(parts))
    else:
        lines.append(f"Packet for {robot}")
        lines.append("Doc A: backup entries")
        for i, it in enumerate(items):
            kp = KIND_PHRASE[it["kind"]][i % 2]
            cp = CK_PHRASE[it["checksum_ok"]][i % 2]
            lines.append(f"- {it['destination']} <- {it['item_name']} ({kp}, {it['version']}, {it['size_kb']} kb, {cp})")
        lines.append("Doc B: end of packet")
    return "\n".join(lines)


def build(seed, n):
    robot = pick(seed, n, "robot", ROBOTS)
    items = make_items(seed, n)
    text = render(seed, n, robot, items)
    facts = {"robot_name": robot, "items": items}
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    seed = args.seed
    for n in range(args.per_task):
        text, facts = build(seed, n)
        row = {
            "id": f"d-s{seed}-t427-{n:02d}",
            "sample_no": 427,
            "input": text,
            "facts": facts,
        }
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
