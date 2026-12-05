#!/usr/bin/env python3
"""Blind validation case generator for family s0427 (task 427)."""

import argparse
import datetime
import hashlib
import json
import sys

CONTROLLERS = [
    "Arm-Cell 4 KX",
    "Arm-Cell 6 KX",
    "FlexCell 220",
    "RoboLine 9",
    "CellMaster 12",
    "Arm-Cell 4 KX",
    "FlexCell 220",
]

PROGRAM_NAMES = [
    "Weld Seam Path", "Pallet Infeed", "Arc Weave", "Part Transfer",
    "Label Place", "Deburr Pass", "Stack Build", "Pick Place",
    "Seam Track", "Fixture Load", "Unload Swing", "Press Feed",
    "Coil Feed", "Trim Line", "Sort Gate",
]

PARAM_NAMES = [
    "Gripper Calibration", "Payload Tuning", "Axis Limits",
    "Tool Offset Set", "Speed Profile", "Home Position",
    "Torque Profile", "Vision Align", "Grip Force", "Approach Guard",
]

VERSIONS = ["v1.02", "v1.03", "v1.7", "v2.4", "v2.14",
            "v3.1", "v3.7", "v0.9", "v4.2", "v2.0"]
EXTS = [".bak", ".bak", ".bkp", ".zip"]
SITES = ["Plant 2 / Bay 4", "Plant 5 / Bay 1", "Annex Line 3",
         "Plant 1 / Bay 7", "West Annex / Bay 2"]
TECHS = ["R. Okafor", "M. Lindqvist", "T. Barros",
         "J. Whitfield", "S. Nakamura", "D. Ferreira"]
SHIFTS = ["day", "swing", "night"]

KIND_CUES = {
    "program": ["program", "PRG"],
    "parameter_set": ["parameter set", "param set", "PARAM"],
}
CK_CUES = {
    "yes": ["checksum ok", "verified", "checksum matches"],
    "no": ["checksum mismatch", "checksum failed", "corrupt"],
}


class R(object):
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def u(self):
        h = hashlib.sha256(("%s-%s-%d" % (self.seed, self.n, self.c)).encode())
        self.c += 1
        return int.from_bytes(h.digest()[:8], "big")

    def pick(self, seq):
        return seq[self.u() % len(seq)]

    def randint(self, a, b):
        return a + self.u() % (b - a + 1)


def kc(r, kind):
    return r.pick(KIND_CUES[kind])


def cc(r, ck):
    return r.pick(CK_CUES[ck])


def date_str(r):
    return datetime.date(2024, r.randint(1, 12), r.randint(1, 28)).isoformat()


def build_facts(r):
    n_items = r.randint(2, 4)
    controller = r.pick(CONTROLLERS)
    used = set()
    items = []
    for _ in range(n_items):
        kind = r.pick(["program", "parameter_set"])
        pool = PROGRAM_NAMES if kind == "program" else PARAM_NAMES
        avail = [x for x in pool if x not in used]
        name = r.pick(avail)
        used.add(name)
        ver = r.pick(VERSIONS)
        ext = r.pick(EXTS)
        backup = name.lower().replace(" ", "_") + "_" + ver.replace(".", "") + ext
        items.append({
            "name": name,
            "kind": kind,
            "version": ver,
            "backup_file": backup,
            "size_bytes": r.randint(700, 90000),
            "checksum_ok": r.pick(["yes", "no"]),
        })
    if len(set(i["kind"] for i in items)) < 2:
        items[0]["kind"] = "parameter_set" if items[0]["kind"] == "program" else "program"
    if len(set(i["checksum_ok"] for i in items)) < 2:
        items[0]["checksum_ok"] = "no" if items[0]["checksum_ok"] == "yes" else "yes"
    return {"controller": controller, "items": items}


def t0(f, r):
    wo = "WO-" + str(r.randint(1200, 9899))
    tech = r.pick(TECHS)
    L = []
    L.append("CELL MAINTENANCE PACKET")
    L.append("Work order " + wo + "    Site: " + r.pick(SITES))
    L.append("Controller under service: " + f["controller"])
    L.append("Technician: " + tech + "    Shift: " + r.pick(SHIFTS))
    L.append("")
    L.append("BACKUP REGISTER")
    L.append("pos  item                     type             version    archive                     size         integrity")
    for i, it in enumerate(f["items"]):
        L.append("%-4d %-24s %-16s %-10s %-26s %9s bytes   %s" % (
            i + 1, it["name"], kc(r, it["kind"]), it["version"],
            it["backup_file"], format(it["size_bytes"], ","), cc(r, it["checksum_ok"])))
    L.append("")
    L.append("Archives staged to the cell server; register closed by " + tech + ".")
    return "\n".join(L)


def t1(f, r):
    L = ["CONTROLLER BACKUP LOG  (" + f["controller"] + ")",
         "timestamp | item | type | version | archive | bytes | integrity"]
    for it in f["items"]:
        ts = "2024-%02d-%02d %02d:%02d" % (r.randint(1, 12), r.randint(1, 28),
                                           r.randint(0, 23), r.randint(0, 59))
        L.append(" | ".join([ts, it["name"], kc(r, it["kind"]), it["version"],
                              it["backup_file"], format(it["size_bytes"], ","),
                              cc(r, it["checksum_ok"])]))
    return "\n".join(L)


def t2(f, r):
    tech = r.pick(TECHS)
    L = ["FIELD SERVICE REPORT",
         "Controller: " + f["controller"],
         "Site: " + r.pick(SITES),
         "Date: " + date_str(r),
         "Technician: " + tech,
         ""]
    for it in f["items"]:
        L.append("- " + it["name"] + " / " + kc(r, it["kind"]) + " / " + it["version"] +
                 " / " + it["backup_file"] + " / " + format(it["size_bytes"], ",") +
                 " bytes / " + cc(r, it["checksum_ok"]))
    L.append("")
    L.append("Report filed by " + tech + ".")
    return "\n".join(L)


def t3(f, r):
    L = ["# export manifest", "[controller] " + f["controller"]]
    for it in f["items"]:
        L.append("[%s] name=\"%s\" ver=%s file=%s size=%s %s" % (
            kc(r, it["kind"]), it["name"], it["version"], it["backup_file"],
            format(it["size_bytes"], ","), cc(r, it["checksum_ok"])))
    return "\n".join(L)


def t4(f, r):
    tech = r.pick(TECHS)
    L = ["Shift handover note - " + r.pick(SITES),
         "Controller: " + f["controller"],
         ""]
    for i, it in enumerate(f["items"]):
        L.append("%d) %s (%s) at %s was written to %s; %s bytes; %s." % (
            i + 1, it["name"], kc(r, it["kind"]), it["version"],
            it["backup_file"], format(it["size_bytes"], ","),
            cc(r, it["checksum_ok"])))
    L.append("")
    L.append("Logged by " + tech + ".")
    return "\n".join(L)


def t5(f, r):
    L = ["BACKUP ARCHIVE INVENTORY - " + f["controller"],
         "size_bytes | backup_file | item | kind | version | checksum"]
    for it in f["items"]:
        L.append("%s | %s | %s | %s | %s | %s" % (
            format(it["size_bytes"], ","), it["backup_file"], it["name"],
            kc(r, it["kind"]), it["version"], cc(r, it["checksum_ok"])))
    return "\n".join(L)


TEMPLATES = [t0, t1, t2, t3, t4, t5]


def template_order(n):
    t = len(TEMPLATES)
    counts = [n // t] * t
    for i in range(n % t):
        counts[i] += 1
    order = []
    rem = counts[:]
    while any(rem):
        for i in range(t):
            if rem[i] > 0:
                order.append(i)
                rem[i] -= 1
    return order


def enforce_variety(facts_list):
    kinds = set()
    cks = set()
    for f in facts_list:
        for it in f["items"]:
            kinds.add(it["kind"])
            cks.add(it["checksum_ok"])
    if len(kinds) < 2 and facts_list:
        it = facts_list[0]["items"][0]
        it["kind"] = "parameter_set" if it["kind"] == "program" else "program"
    if len(cks) < 2 and facts_list:
        it = facts_list[0]["items"][0]
        it["checksum_ok"] = "no" if it["checksum_ok"] == "yes" else "yes"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    n = args.per_task
    facts_list = [build_facts(R(args.seed, i)) for i in range(n)]
    enforce_variety(facts_list)
    order = template_order(n)
    rows = []
    for i in range(n):
        f = facts_list[i]
        txt = TEMPLATES[order[i]](f, R(args.seed, i))
        rows.append({
            "id": "v-s0427-%02d" % i,
            "sample_no": 427,
            "input": txt,
            "facts": f,
        })
    for row in rows:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
