import argparse
import hashlib
import json
import sys

TASK_SNIPPETS = {}

SITES = [
    "Willow Creek Elementary School",
    "Pine Ridge Cabin Co-op",
    "Harbor Supply Co",
    "Maple Street Fire Station",
    "Lakeside Water Plant",
    "Northfield Grain Depot",
    "Cedar Hill Library",
    "Riverbend Dental Clinic",
    "Oakmont Community Center",
    "Summit Ridge Church",
]

MOUNTS = [
    ("rooftop", ["roof-mounted", "rooftop array", "roof mount"]),
    ("ground", ["ground-mounted", "ground mount", "fixed-tilt on grade"]),
    ("carport", ["solar carport", "carport canopy", "parking canopy"]),
]
INVERTERS = [
    ("string", ["string inverter", "string inverters"]),
    ("micro", ["microinverters", "module-level microinverter"]),
    ("central", ["central inverter", "skid-mounted central inverter"]),
]
BATTERIES = [
    ("with_battery", ["battery storage installed", "energy storage system (ESS) installed", "battery bank"]),
    ("no_battery", ["no battery storage", "PV only", "no ESS"]),
]
INTERCONN = [
    ("grid_tied", ["grid-tied", "utility interconnection", "net metering"]),
    ("off_grid", ["off-grid", "stand-alone system", "no utility connection"]),
]
PURPOSES = [
    ("document_review", ["document review", "closeout paperwork review", "desk review"]),
    ("field_inspection", ["field inspection", "on-site inspection", "site walk"]),
    ("combined", ["full closeout review and site inspection", "document review and field inspection"]),
]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(items, seed, n, salt):
    return items[h(seed, n, salt) % len(items)]


def make_row(seed, n):
    k = seed * 100 + n
    project = f"SP-{1000 + (h(seed, n, 'pid') % 8999)}"
    site = pick(SITES, seed, n, "site")
    kw_int = 5 + (h(seed, n, 'kw') % 480)
    kw_frac = h(seed, n, 'kwf') % 10
    kw_str = f"{kw_int}.{kw_frac}" if kw_frac else f"{kw_int}"
    mount, mcues = pick(MOUNTS, seed, n, "mount")
    inv, icues = pick(INVERTERS, seed, n, "inv")
    bat, bcues = pick(BATTERIES, seed, n, "bat")
    ic, ccues = pick(INTERCONN, seed, n, "ic")
    pur, pcues = pick(PURPOSES, seed, n, "pur")
    mc = pick(mcues, seed, n, "mc")
    ivc = pick(icues, seed, n, "ivc")
    bc = pick(bcues, seed, n, "bc")
    cc = pick(ccues, seed, n, "cc")
    pc = pick(pcues, seed, n, "pc")
    style = h(seed, n, 'style') % 3
    if style == 0:
        text = (f"Closeout record. Project No. {project}. Site: {site}. "
                f"DC nameplate {kw_str} kW, {mc}. Inverter: {ivc}. "
                f"Storage: {bc}. Connection: {cc}. Requested: {pc}.")
    elif style == 1:
        text = (f"Packet cover sheet\nSite name: {site}\nProject # {project}\n"
                f"Array {mc} with {ivc}; {bc}; {cc}.\n"
                f"DC size {kw_str} kW. Scope: {pc}.")
    else:
        text = (f"Register row | {project} | {site} | {kw_str} kW DC | {mc} | {ivc} | {bc} | {cc} | {pc}")
    facts = {
        "project_id": project,
        "site_name": site,
        "system_kw": float(kw_str),
        "mount_type": mount,
        "inverter_type": inv,
        "battery": bat,
        "interconnection": ic,
        "purpose": pur,
    }
    return {
        "id": f"d-s{seed}-t773-{n:02d}",
        "sample_no": 432,
        "input": text,
        "facts": facts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
