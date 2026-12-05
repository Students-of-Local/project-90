import argparse
import hashlib
import json
import sys

SAMPLE_NO = 432

MOUNT_VALUES = ["rooftop", "ground", "carport"]
INVERTER_VALUES = ["string", "micro", "central"]
BATTERY_VALUES = ["with_battery", "no_battery"]
INTERCONNECTION_VALUES = ["grid_tied", "off_grid"]
PURPOSE_VALUES = ["document_review", "field_inspection", "combined"]

MOUNT_CUES = {
    "rooftop": ["roof-mounted", "rooftop array", "roof mount"],
    "ground": ["ground-mounted", "ground mount", "fixed-tilt on grade"],
    "carport": ["solar carport", "carport canopy", "parking canopy"],
}
INVERTER_CUES = {
    "string": ["string inverter", "string inverters"],
    "micro": ["microinverters", "module-level microinverter"],
    "central": ["central inverter", "skid-mounted central inverter"],
}
BATTERY_CUES = {
    "with_battery": ["battery storage installed", "energy storage system (ESS) installed", "battery bank"],
    "no_battery": ["no battery storage", "PV only", "no ESS"],
}
INTERCONNECTION_CUES = {
    "grid_tied": ["grid-tied", "utility interconnection", "net metering"],
    "off_grid": ["off-grid", "stand-alone system", "no utility connection"],
}
PURPOSE_CUES = {
    "document_review": ["document review", "closeout paperwork review", "desk review"],
    "field_inspection": ["field inspection", "on-site inspection", "site walk"],
    "combined": ["full closeout review and site inspection", "document review and field inspection"],
}

SITE_NAMES = [
    "Willow Creek Elementary School",
    "Pine Ridge Cabin Co-op",
    "Harbor Supply Co",
    "Cedar Hollow Library",
    "Maple Street Apartments",
    "Northgate Transit Depot",
    "Silver Birch Winery",
    "Red Mesa Community Center",
    "Lakeview Medical Annex",
    "Juniper Flats Warehouse",
    "Stonebridge Academy",
    "Copperline Manufacturing",
    "Fernwood Senior Living",
    "Blue Heron Marina",
    "Aspen Grove Market",
    "Millbrook Fire Station",
    "Sagebrush Solar Farm",
    "Riverbend Pump House",
    "Oak Terrace Offices",
    "Windrow Cold Storage",
]
KW_VALUES = [12, 18.6, 25, 38.4, 42, 75, 99.5, 120, 150, 210, 5.5, 8.2, 64, 88.8, 33, 47.2, 56, 81, 104, 132]

def digest(seed, n, label):
    return hashlib.sha256(f"{seed}-{n}-{label}".encode()).digest()

def pick(seq, d, off=0):
    return seq[int.from_bytes(d[off:off+4], "big") % len(seq)]

def fmt_kw(x):
    if isinstance(x, int):
        return str(x)
    return f"{x:g}"

def make_input(t, pid, site, kwstr, mount_cue, inv_cue, bat_cue, int_cue, purpose_cue):
    if t == 0:
        return f"""CLOSEOUT PACKET — COVER SHEET
Project No. {pid}
Site: {site}
DC nameplate: {kwstr} kW
Array: {mount_cue}
Inverters: {inv_cue}
Storage: {bat_cue}
Interconnection: {int_cue}
Review requested: {purpose_cue}
Attach the completed closeout packet for the above project. The reviewer should prepare the checklist from the submitted record set.
"""
    if t == 1:
        return f"""MEMORANDUM
To: Project Review Desk
From: Project Controls
Re: Closeout request — {site}
Project # {pid}
The completed installation at {site} is ready for {purpose_cue}. The array is {mount_cue} with {inv_cue}; {bat_cue}; {int_cue}. Nameplate DC capacity is {kwstr} kW. Please prepare the checklist for the completed project.
"""
    if t == 2:
        return f"""COMMISSIONING REPORT — SECTION 4
Project No. {pid}
Customer: {site}
System: {kwstr} kW DC, {mount_cue}, {inv_cue}, {bat_cue}, {int_cue}.
Disposition: {purpose_cue}. The completed project is released for the requested review.
"""
    if t == 3:
        return f"""WORK ORDER PACKET
WO line: Project # {pid} — {site}
Scope: completed solar installation, {kwstr} kW DC.
Mounting: {mount_cue}
Power conversion: {inv_cue}
Storage: {bat_cue}
Grid: {int_cue}
Action: {purpose_cue}
Prepare the checklist for the completed installation.
"""
    if t == 4:
        return f"""INVOICE SCHEDULE
Vendor: Northline Electrical Supply
Project No. {pid}
Site: {site}
Line 1: PV array, {kwstr} kW DC, {mount_cue}
Line 2: {inv_cue}
Line 3: {bat_cue}
Line 4: {int_cue}
Service requested: {purpose_cue}
Completed installation; issue the closeout checklist.
"""
    if t == 5:
        return f"""PERMIT CLOSEOUT — REQUEST FOR CHECKLIST
Project # {pid}
Site name: {site}
The installation is complete. DC nameplate {kwstr} kW. It is {mount_cue}; {inv_cue}; {bat_cue}; {int_cue}. The authority needs {purpose_cue}.
"""
    if t == 6:
        return f"""SITE VISIT REQUEST
Project No. {pid}
Location: {site}
Capacity: {kwstr} kW
Configuration: {mount_cue}, {inv_cue}, {bat_cue}, {int_cue}
Visit type: {purpose_cue}
Notes: Completed installation; prepare checklist.
"""
    if t == 7:
        return f"""DESK REVIEW ASSIGNMENT
Assignment for {site}, Project # {pid}.
The closeout file covers a {kwstr} kW DC system that is {mount_cue} with {inv_cue}, {bat_cue}, and {int_cue}. Review type: {purpose_cue}.
"""
    if t == 8:
        return f"""COMBINED REVIEW WORK ORDER
Project No. {pid}
Site: {site}
System data: {kwstr} kW; {mount_cue}; {inv_cue}; {bat_cue}; {int_cue}.
Requested service: {purpose_cue}.
The completed installation requires the checklist to cover the requested scope.
"""
    return f"""DELIVERY LOG — CLOSEOUT REGISTER
Row 1: Project # {pid} | Site {site} | DC {kwstr} kW | {mount_cue} | {inv_cue} | {bat_cue} | {int_cue} | {purpose_cue}
Notes: Completed solar installation project; issue checklist.
"""

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, default=10)
    args = ap.parse_args()
    n_rows = args.per_task
    used_sites = set()
    used_pids = set()
    used_ids = set()
    used_inputs = set()
    rows = []
    for n in range(n_rows):
        d = digest(args.seed, n, "facts")
        pid_num = 1000 + int.from_bytes(d[0:4], "big") % 9000
        pid = f"SP-{pid_num:04d}"
        while pid in used_pids:
            pid_num += 1
            if pid_num > 9999:
                pid_num = 1000
            pid = f"SP-{pid_num:04d}"
        used_pids.add(pid)
        site_idx = (n + int.from_bytes(d[4:8], "big")) % len(SITE_NAMES)
        site = SITE_NAMES[site_idx]
        while site in used_sites:
            site_idx = (site_idx + 1) % len(SITE_NAMES)
            site = SITE_NAMES[site_idx]
        used_sites.add(site)
        kw = KW_VALUES[int.from_bytes(d[8:12], "big") % len(KW_VALUES)]
        kwstr = fmt_kw(kw)
        mount = MOUNT_VALUES[n % len(MOUNT_VALUES)]
        inverter = INVERTER_VALUES[(n + 1) % len(INVERTER_VALUES)]
        battery = BATTERY_VALUES[n % len(BATTERY_VALUES)]
        interconnection = INTERCONNECTION_VALUES[(n + 1) % len(INTERCONNECTION_VALUES)]
        purpose = PURPOSE_VALUES[n % len(PURPOSE_VALUES)]
        mount_cue = pick(MOUNT_CUES[mount], digest(args.seed, n, "mount"))
        inv_cue = pick(INVERTER_CUES[inverter], digest(args.seed, n, "inverter"))
        bat_cue = pick(BATTERY_CUES[battery], digest(args.seed, n, "battery"))
        int_cue = pick(INTERCONNECTION_CUES[interconnection], digest(args.seed, n, "interconnection"))
        purpose_cue = pick(PURPOSE_CUES[purpose], digest(args.seed, n, "purpose"))
        t = n % 10
        inp = make_input(t, pid, site, kwstr, mount_cue, inv_cue, bat_cue, int_cue, purpose_cue)
        norm = " ".join(inp.lower().split())
        while norm in used_inputs:
            inp += f"Ref {args.seed}-{n}\n"
            norm = " ".join(inp.lower().split())
        used_inputs.add(norm)
        idh = hashlib.sha256(f"{args.seed}-{n}-id".encode()).hexdigest()[:10]
        rid = f"v-{idh}"
        while rid in used_ids:
            idh = hashlib.sha256(f"{args.seed}-{n}-id-{idh}".encode()).hexdigest()[:10]
            rid = f"v-{idh}"
        used_ids.add(rid)
        facts = {
            "project_id": pid,
            "site_name": site,
            "system_kw": kw,
            "mount_type": mount,
            "inverter_type": inverter,
            "battery": battery,
            "interconnection": interconnection,
            "purpose": purpose,
        }
        rows.append({"id": rid, "sample_no": SAMPLE_NO, "input": inp, "facts": facts})
    for row in rows:
        sys.stdout.write(json.dumps(row, separators=(",", ":")) + "\n")

if __name__ == "__main__":
    main()
