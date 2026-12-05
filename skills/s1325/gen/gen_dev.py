import argparse
import hashlib
import json
import sys


def get_hash_int(seed, sample_no, idx, salt=""):
    h = hashlib.sha256(f"{seed}-{sample_no}-{idx}-{salt}".encode("utf-8")).hexdigest()
    return int(h, 16)


def generate_case(seed, sample_no, idx):
    case_id = f"d-s{seed}-t{sample_no}-{idx:02d}"
    rng_val = get_hash_int(seed, sample_no, idx, "main")

    # Number of records in this case: 2 to 4
    n_records = 2 + (rng_val % 3)
    
    # Possible tag prefixes
    prefixes = ["NID", "ONT", "MUX", "RTR", "SW", "DSLAM", "OLT", "FW"]
    loc_types = ["R", "Cabinet", "Shelf", "Bay"]

    # Lifecycle status cue mappings
    status_cues = {
        "active": ["in service", "active", "live"],
        "retired": ["retired", "decommissioned", "removed from service"]
    }
    # Field check cue mappings
    field_cues = {
        "read": ["label read", "read on site", "found and read"],
        "not_found": ["not found on site", "could not locate", "no unit at location"]
    }

    # We want varied situations: verified, serial_mismatch, location_mismatch, both_mismatch, missing_in_field, retired_but_present
    scenarios = [
        "verified_active",
        "verified_retired",
        "serial_mismatch",
        "location_mismatch",
        "both_mismatch",
        "missing_active",
        "retired_present"
    ]

    records = []
    for r_i in range(n_records):
        r_rng = get_hash_int(seed, sample_no, idx, f"rec-{r_i}")
        prefix = prefixes[(r_rng + r_i) % len(prefixes)]
        tag_num = 1000 + ((r_rng // 10) % 8999)
        asset_tag = f"{prefix}-{tag_num}"

        serial_letters = ["FT", "ZX", "QA", "LM", "PK", "AB", "CD", "HG", "TR", "NW"][r_rng % 10]
        serial_num = 10000 + ((r_rng // 100) % 89999)
        db_serial = f"{serial_letters}{serial_num}"

        loc_type = loc_types[r_rng % len(loc_types)]
        if loc_type == "R":
            db_loc = f"R{(r_rng % 20) + 1:02d}-U{(r_rng % 40) + 1:02d}"
        elif loc_type == "Cabinet":
            cab_names = ["North Annex", "South Room", "East Data Hall", "Main Vault", "West MDF"]
            db_loc = f"Cabinet {cab_names[r_rng % len(cab_names)]}"
        elif loc_type == "Shelf":
            db_loc = f"Shelf {(r_rng % 12) + 1}"
        else:
            db_loc = f"Bay {(r_rng % 8) + 1}-Shelf {(r_rng % 4) + 1}"

        # Choose scenario
        scen = scenarios[(idx + r_i + (r_rng % 3)) % len(scenarios)]

        if scen == "verified_active":
            db_status = "active"
            field_check = "read"
            # Case match or exact match
            field_serial = db_serial
            field_location = db_loc
        elif scen == "verified_retired":
            db_status = "retired"
            field_check = "not_found"
            field_serial = "-"
            field_location = "-"
        elif scen == "serial_mismatch":
            db_status = "active"
            field_check = "read"
            field_serial = f"{serial_letters}{serial_num + 1}"
            field_location = db_loc
        elif scen == "location_mismatch":
            db_status = "active"
            field_check = "read"
            field_serial = db_serial
            if loc_type == "R":
                field_location = f"R{(r_rng % 20) + 2:02d}-U{(r_rng % 40) + 1:02d}"
            elif loc_type == "Cabinet":
                field_location = "Cabinet North Annex" if db_loc != "Cabinet North Annex" else "Cabinet South Room"
            else:
                field_location = f"{db_loc}-B"
        elif scen == "both_mismatch":
            db_status = "active"
            field_check = "read"
            field_serial = f"{serial_letters}{serial_num + 5}"
            if loc_type == "R":
                field_location = f"R{(r_rng % 20) + 3:02d}-U01"
            else:
                field_location = "Cabinet Staging"
        elif scen == "missing_active":
            db_status = "active"
            field_check = "not_found"
            field_serial = "-"
            field_location = "-"
        elif scen == "retired_present":
            db_status = "retired"
            field_check = "read"
            field_serial = db_serial
            field_location = db_loc
        else:
            db_status = "active"
            field_check = "read"
            field_serial = db_serial
            field_location = db_loc

        records.append({
            "asset_tag": asset_tag,
            "db_serial": db_serial,
            "db_location": db_loc,
            "db_status": db_status,
            "field_check": field_check,
            "field_serial": field_serial,
            "field_location": field_location,
            "_status_cue": status_cues[db_status][(r_rng + idx) % len(status_cues[db_status])],
            "_field_cue": field_cues[field_check][(r_rng + idx) % len(field_cues[field_check])],
        })

    # Lay out input in 3 different styles: table/register, packet/work log, running prose
    layout_mode = idx % 3

    if layout_mode == 0:
        # Register / Table format
        lines = []
        lines.append("TELECOMMUNICATIONS INFRASTRUCTURE DATABASE VERIFICATION AUDIT")
        lines.append("==============================================================")
        lines.append("DATABASE EXTRACT (EQUIPMENT REGISTER):")
        lines.append("Asset Tag    | DB Serial   | DB Location          | DB Status")
        lines.append("-------------+-------------+----------------------+--------------------")
        for r in records:
            lines.append(f"{r['asset_tag']:<12} | {r['db_serial']:<11} | {r['db_location']:<20} | {r['_status_cue']}")
        lines.append("")
        lines.append("FIELD WALK-THROUGH LOG:")
        lines.append("Asset Tag    | Field Verification  | Read Serial | Found Location")
        lines.append("-------------+---------------------+-------------+--------------------")
        for r in records:
            lines.append(f"{r['asset_tag']:<12} | {r['_field_cue']:<19} | {r['field_serial']:<11} | {r['field_location']}")
        input_text = "\n".join(lines)

    elif layout_mode == 1:
        # Packet of short field audit forms / sheets
        lines = []
        lines.append("SITE WALK-THROUGH AND INVENTORY RECONCILIATION DOSSIER")
        lines.append("Work Order WO-2024-" + str(1000 + idx))
        lines.append("")
        for i, r in enumerate(records, 1):
            lines.append(f"--- ASSET VERIFICATION RECORD #{i} ---")
            lines.append(f"Asset Tag ID: {r['asset_tag']}")
            lines.append(f"Central Inventory Record: serial {r['db_serial']}, assigned to {r['db_location']}, status is {r['_status_cue']}.")
            lines.append(f"Technician Walk-Through Inspection: result was {r['_field_cue']}.")
            lines.append(f"Field Tag Readout: Serial Number {r['field_serial']} at location {r['field_location']}.")
            lines.append("")
        input_text = "\n".join(lines).strip()

    else:
        # Running prose / narrative field memo
        paras = []
        paras.append("MEMORANDUM: Central Office Telecom Equipment Audit")
        paras.append("During today's facility walk-through, our technicians audited the active and decommissioned hardware records against the central telecom database. Below are the comparative findings for each tracked unit.")
        for r in records:
            if idx % 2 == 0:
                # Asset tag first
                p = (f"{r['asset_tag']} is listed in the database under serial {r['db_serial']} "
                     f"at {r['db_location']} with lifecycle state {r['_status_cue']}. "
                     f"During physical site inspection, the technician recorded: {r['_field_cue']}, "
                     f"noting physical serial {r['field_serial']} at inspected site {r['field_location']}.")
            else:
                # Mid-sentence asset tag
                p = (f"Reviewing hardware item {r['asset_tag']}, the central database lists serial {r['db_serial']} "
                     f"positioned at {r['db_location']}, marked as {r['_status_cue']}. "
                     f"Our walk-through verification check concluded {r['_field_cue']}; "
                     f"the unit exhibited serial {r['field_serial']} at {r['field_location']}.")
            paras.append(p)
        input_text = "\n\n".join(paras)

    # Clean facts matching schema
    clean_records = []
    for r in records:
        clean_records.append({
            "asset_tag": r["asset_tag"],
            "db_serial": r["db_serial"],
            "db_location": r["db_location"],
            "db_status": r["db_status"],
            "field_check": r["field_check"],
            "field_serial": r["field_serial"],
            "field_location": r["field_location"]
        })

    return {
        "id": case_id,
        "sample_no": sample_no,
        "input": input_text,
        "facts": {
            "records": clean_records
        }
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    sample_no = 1325
    for i in range(args.per_task):
        case = generate_case(args.seed, sample_no, i)
        print(json.dumps(case))


if __name__ == "__main__":
    main()
