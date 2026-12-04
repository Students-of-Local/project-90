#!/usr/bin/env python3
"""Development case generator for family s0432.

Prints N rows per sample_no. No randomness module: choices derive from sha256.
"""
import argparse
import hashlib
import json

SAMPLE_NO = 432
TASK_ID = "16573"

PROJECT_NAMES = [
    "Willow Creek Clinic Rooftop PV",
    "Harbor Supply Co Carport Array",
    "Oak Lane Residence",
    "Maple Ridge Warehouse Array",
    "Cedar Point School Ground Mount",
    "Riverside Dental Rooftop",
    "Pine Hollow Farm Shed Array",
    "Summit Storage Depot PV",
    "Elm Street Duplex Roof",
    "Lakeview Medical Carport",
    "Granite Hill Ground Array",
    "Birch Lane Townhome",
]

REVIEW_TYPES = ["internal_review", "jurisdiction_inspection"]
REVIEW_CUES = {
    "internal_review": ["internal quality review", "pre-handoff QA review", "company QA closeout review"],
    "jurisdiction_inspection": ["AHJ final inspection", "final inspection by the building department", "city final electrical inspection"],
}

MOUNT_TYPES = ["roof_mount", "ground_mount", "carport"]
MOUNT_CUES = {
    "roof_mount": ["roof-mounted array", "racking on the roof", "rooftop array"],
    "ground_mount": ["ground-mounted array", "pile-driven ground racking", "ground mount on concrete piers"],
    "carport": ["solar carport", "parking canopy array", "carport structure"],
}

ROOF_MATERIALS = ["composition_shingle", "tile", "standing_seam_metal", "flat_membrane", "no_roof"]
ROOF_CUES = {
    "composition_shingle": ["composition shingle roof", "asphalt shingle"],
    "tile": ["concrete tile roof", "clay tile", "tile roof"],
    "standing_seam_metal": ["standing seam metal roof", "standing-seam"],
    "flat_membrane": ["flat TPO roof", "membrane roof", "low-slope EPDM membrane"],
    "no_roof": ["no roof surface involved", "not on a building roof"],
}

INVERTER_TYPES = ["string_inverter", "microinverter", "central_inverter"]
INVERTER_CUES = {
    "string_inverter": ["string inverter", "string inverters"],
    "microinverter": ["microinverters", "module-level microinverter"],
    "central_inverter": ["central inverter", "central inverter skid"],
}

BATTERY_TYPES = ["none", "ac_coupled", "dc_coupled"]
BATTERY_CUES = {
    "none": ["no battery storage", "no energy storage installed"],
    "ac_coupled": ["AC-coupled battery", "AC coupled storage"],
    "dc_coupled": ["DC-coupled battery", "hybrid inverter with DC-coupled storage"],
}

INTERCONNECTION_TYPES = ["net_metered", "zero_export"]
INTERCONNECTION_CUES = {
    "net_metered": ["net metered", "net energy metering", "exports to the grid"],
    "zero_export": ["zero export", "export limiting", "no export to the grid"],
}

OCCUPANCY_TYPES = ["residential", "commercial"]
OCCUPANCY_CUES = {
    "residential": ["single-family home", "residential customer", "homeowner"],
    "commercial": ["commercial building", "commercial customer", "warehouse", "clinic"],
}

UTILITY_TYPES = ["pto_received", "pto_pending"]
UTILITY_CUES = {
    "pto_received": ["PTO letter received", "permission to operate granted"],
    "pto_pending": ["PTO pending", "awaiting permission to operate", "PTO not yet issued"],
}

MONITORING_TYPES = ["monitoring_installed", "no_monitoring"]
MONITORING_CUES = {
    "monitoring_installed": ["monitoring installed", "production monitoring gateway installed"],
    "no_monitoring": ["no monitoring", "monitoring not included"],
}

PERMIT_PREFIXES = ["BP-", "EL-", "PV-", "2024-PV-", "BLD-"]


def h(seed, n, salt):
    return int(hashlib.sha256(f"{seed}-{n}-{salt}".encode()).hexdigest(), 16)


def pick(seq, seed, n, salt):
    return seq[h(seed, n, salt) % len(seq)]


def fmt_num(value, seed, n, salt):
    # value: integer; thousands commas in some rows
    if value >= 1000 and h(seed, n, salt) % 2 == 0:
        return f"{value:,}"
    return str(value)


def build_case(seed, n):
    project = pick(PROJECT_NAMES, seed, n, "proj")
    prefix = pick(PERMIT_PREFIXES, seed, n, "pre")
    permit_num = f"{prefix}{1000 + h(seed, n, 'pnum') % 8999}"
    if prefix.endswith("-"):
        permit_text = permit_num
    else:
        permit_text = permit_num

    review = pick(REVIEW_TYPES, seed, n, "rev")
    mount = pick(MOUNT_TYPES, seed, n, "mnt")
    if mount == "carport":
        roof = "no_roof"
    elif mount == "ground_mount":
        roof = "no_roof"
    else:
        roof = pick([r for r in ROOF_MATERIALS if r != "no_roof"], seed, n, "roof")
    inverter = pick(INVERTER_TYPES, seed, n, "inv")
    battery = pick(BATTERY_TYPES, seed, n, "bat")
    interconnection = pick(INTERCONNECTION_TYPES, seed, n, "ic")
    if mount == "roof_mount":
        occupancy = pick(OCCUPANCY_TYPES, seed, n, "occ")
    else:
        occupancy = "commercial" if h(seed, n, "occc") % 3 else "residential"
    utility = pick(UTILITY_TYPES, seed, n, "util")
    monitoring = pick(MONITORING_TYPES, seed, n, "mon")

    size_kw = round(8.0 + (h(seed, n, "size") % 3500) / 100.0, 1)
    module_count = 20 + h(seed, n, "mods") % 180
    circuit_count = 2 + h(seed, n, "circ") % 10

    facts = {
        "project_name": project,
        "permit_number": permit_text,
        "review_type": review,
        "mount_type": mount,
        "roof_material": roof,
        "inverter_type": inverter,
        "battery_storage": battery,
        "interconnection": interconnection,
        "occupancy": occupancy,
        "utility_status": utility,
        "monitoring": monitoring,
        "system_size_kw": size_kw,
        "module_count": module_count,
        "circuit_count": circuit_count,
    }

    rev_cue = pick(REVIEW_CUES[review], seed, n, "revc")
    mount_cue = pick(MOUNT_CUES[mount], seed, n, "mntc")
    roof_cue = pick(ROOF_CUES[roof], seed, n, "roofc")
    inv_cue = pick(INVERTER_CUES[inverter], seed, n, "invc")
    bat_cue = pick(BATTERY_CUES[battery], seed, n, "batc")
    ic_cue = pick(INTERCONNECTION_CUES[interconnection], seed, n, "icc")
    occ_cue = pick(OCCUPANCY_CUES[occupancy], seed, n, "occc2")
    util_cue = pick(UTILITY_CUES[utility], seed, n, "utilc")
    mon_cue = pick(MONITORING_CUES[monitoring], seed, n, "monc")

    mods_txt = fmt_num(module_count, seed, n, "modtxt")
    kw_txt = f"{size_kw}"
    layout = h(seed, n, "layout") % 3

    if layout == 0:
        text = (
            f"Closeout packet. Project {project} (permit {permit_text}). "
            f"Scope: {mount_cue} on {roof_cue}; {inv_cue}; {bat_cue}. "
            f"Host site is a {occ_cue}; interconnection is {ic_cue}. "
            f"Utility status: {util_cue}. {mon_cue}. "
            f"DC system size {kw_txt} kW with {mods_txt} modules on {circuit_count} circuits. "
            f"Purpose of this packet: {rev_cue}."
        )
    elif layout == 1:
        text = (
            f"As-built register\n"
            f"Field | Value\n"
            f"Project | {project}\n"
            f"Permit | {permit_text}\n"
            f"Modules | {mods_txt}\n"
            f"DC size kW | {kw_txt}\n"
            f"Circuits | {circuit_count}\n"
            f"Notes | {mount_cue}, {roof_cue}, {inv_cue}, {bat_cue}, {ic_cue}, {occ_cue}, {util_cue}, {mon_cue}\n"
            f"Review requested: {rev_cue}"
        )
    else:
        text = (
            f"Packet of three documents.\n"
            f"Doc 1 (cover): {project} closeout, permit {permit_text}, {rev_cue}.\n"
            f"Doc 2 (design): {mount_cue} over {roof_cue}. {inv_cue} architecture with {bat_cue}. "
            f"Interconnection {ic_cue}; {occ_cue}.\n"
            f"Doc 3 (close): {util_cue}; {mon_cue}. Total {kw_txt} kW DC, {mods_txt} modules, {circuit_count} circuits."
        )

    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        text, facts = build_case(args.seed, n)
        row = {
            "id": f"d-s{args.seed}-t{SAMPLE_NO}-{n:02d}",
            "sample_no": SAMPLE_NO,
            "input": text,
            "facts": facts,
        }
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
