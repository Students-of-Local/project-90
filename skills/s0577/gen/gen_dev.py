import argparse
import hashlib
import json
import sys


def get_hash_int(seed, task_id, sample_idx, sub=0):
    h = hashlib.sha256(f"{seed}-{task_id}-{sample_idx}-{sub}".encode()).hexdigest()
    return int(h, 16)


CUSTOMER_DATA = [
    ("Cascade Civil Constructors", "contractor", "contractor"),
    ("Apex Engineering Group", "contractor", "engineering contractor"),
    ("Summit Heavy Construction", "contractor", "construction firm"),
    ("Tri-County Water Authority", "government_entity", "municipal water district"),
    ("State Department of Natural Resources", "government_entity", "agency"),
    ("Regional Environmental Protection Board", "government_entity", "government entity"),
    ("Arthur Pendelton", "public_member", "member of the public"),
    ("Elena Rostova", "public_member", "citizen"),
    ("Marcus Vance", "public_member", "homeowner"),
    ("Pacific Infrastructure Works", "contractor", "contractor"),
    ("Clearwater Conservation District", "government_entity", "municipal water district"),
    ("Beatrice Holloway", "public_member", "citizen"),
]

DELIVERY_METHODS = [
    ("email_attachment", "email attachment"),
    ("email_attachment", "email"),
    ("secure_portal", "secure portal"),
    ("secure_portal", "web portal download"),
    ("ftp_push", "FTP push"),
    ("ftp_push", "sFTP transfer"),
    ("hardcopy_mail", "postal mail"),
    ("hardcopy_mail", "printed hardcopy report"),
]

BASINS = [
    "Willamette River Basin",
    "Snake River Basin",
    "Deschutes River Basin",
    "Rogue River Basin",
    "Umpqua River Basin",
    "Yakima River Basin",
]

PARAM_POOL = [
    ("00060", "Discharge (cfs)"),
    ("00065", "Gage Height (ft)"),
    ("00010", "Water Temperature (C)"),
    ("00095", "Specific Conductance (uS/cm)"),
    ("00300", "Dissolved Oxygen (mg/L)"),
    ("00400", "pH (std units)"),
    ("80154", "Suspended Sediment Conc (mg/L)"),
]

STATION_TEMPLATES = [
    ("OR-WLM-01", "Willamette River at Portland"),
    ("OR-WLM-02", "Willamette River at Salem"),
    ("OR-WLM-03", "Willamette River at Corvallis"),
    ("OR-SNK-01", "Snake River near Brownlee"),
    ("OR-SNK-02", "Snake River at Hells Canyon"),
    ("OR-DSC-01", "Deschutes River near Bend"),
    ("OR-DSC-02", "Deschutes River at Moody"),
    ("OR-ROG-01", "Rogue River near Agness"),
    ("OR-ROG-02", "Rogue River at Grants Pass"),
    ("OR-UMP-01", "Umpqua River near Elkton"),
    ("WA-YAK-01", "Yakima River at Cle Elum"),
    ("WA-YAK-02", "Yakima River near Umtanum"),
]


def generate_case(seed, sample_idx):
    hval = get_hash_int(seed, 577, sample_idx, 0)
    req_num = 1000 + (hval % 8000)
    request_id = f"REQ-2026-{req_num}"

    cust_entry = CUSTOMER_DATA[(hval + sample_idx) % len(CUSTOMER_DATA)]
    customer_name = cust_entry[0]
    customer_type = cust_entry[1]
    customer_type_cue = cust_entry[2]

    dm_entry = DELIVERY_METHODS[(hval // 7 + sample_idx) % len(DELIVERY_METHODS)]
    delivery_method = dm_entry[0]
    delivery_method_cue = dm_entry[1]

    basin_idx = (hval // 13 + sample_idx) % len(BASINS)
    requested_basin = BASINS[basin_idx]

    # Choose 1 or 2 requested parameter codes
    p_indices = [(hval // 17) % len(PARAM_POOL), ((hval // 17) + 1 + (hval % 3)) % len(PARAM_POOL)]
    if p_indices[0] == p_indices[1]:
        p_indices[1] = (p_indices[0] + 1) % len(PARAM_POOL)
    requested_param_codes = [PARAM_POOL[p_indices[0]][0]]
    if (hval % 2) == 1:
        requested_param_codes.append(PARAM_POOL[p_indices[1]][0])

    # Stations: generate 2 to 3 stations
    num_stations = 2 if ((hval % 5) < 3) else 3
    stations = []
    for s_idx in range(num_stations):
        st_hval = get_hash_int(seed, 577, sample_idx, 10 + s_idx)
        tpl = STATION_TEMPLATES[(st_hval + s_idx * 3) % len(STATION_TEMPLATES)]
        st_id = f"{tpl[0]}-{sample_idx:02d}"
        st_name = tpl[1]

        # Status
        is_act = (st_hval % 4) != 0
        station_status = "active" if is_act else "inactive"

        # Basin: first station typically matches or doesn't depending on seed/sample
        if s_idx == 0 and (st_hval % 4 != 0):
            basin_name = requested_basin
        elif s_idx == 1 and (st_hval % 3 == 0):
            basin_name = requested_basin
        else:
            other_basin = BASINS[(basin_idx + 1 + (st_hval % (len(BASINS) - 1))) % len(BASINS)]
            basin_name = other_basin

        # Parameters for station
        num_params = 1 + (st_hval % 3)
        station_params = []
        used_codes = set()

        # Ensure we sometimes include requested code
        include_req = (st_hval % 2 == 0) or (basin_name == requested_basin and s_idx == 0)
        if include_req:
            req_code = requested_param_codes[0]
            # find name
            pname = [p[1] for p in PARAM_POOL if p[0] == req_code][0]
            rec_count = 120 + (st_hval % 40) * 25
            station_params.append({
                "parameter_code": req_code,
                "parameter_name": pname,
                "record_count": rec_count
            })
            used_codes.add(req_code)

        for p_i in range(num_params):
            cand = PARAM_POOL[(st_hval + p_i * 2) % len(PARAM_POOL)]
            if cand[0] not in used_codes:
                rec_count = 100 + ((st_hval + p_i * 19) % 35) * 30
                station_params.append({
                    "parameter_code": cand[0],
                    "parameter_name": cand[1],
                    "record_count": rec_count
                })
                used_codes.add(cand[0])

        stations.append({
            "station_id": st_id,
            "station_name": st_name,
            "basin_name": basin_name,
            "station_status": station_status,
            "parameters": station_params
        })

    # Formatting input layout
    # Layout variations: 0: Register/table format, 1: Running prose / technical memorandum, 2: Short document packet
    layout_mode = sample_idx % 3
    use_comma = (sample_idx % 2 == 1)

    def fmt_num(val):
        if use_comma and val >= 1000:
            return f"{val:,}"
        return str(val)

    # Status cues
    active_cues = ["active", "in service", "currently operating"]
    inactive_cues = ["inactive", "decommissioned", "out of service"]

    def get_st_status_cue(status, h):
        if status == "active":
            return active_cues[h % len(active_cues)]
        return inactive_cues[h % len(inactive_cues)]

    input_text = ""
    if layout_mode == 0:
        # Register / Table format
        # First words variation: sometimes starts with customer name
        start_with_name = (sample_idx % 2 == 0)
        header_part = ""
        if start_with_name:
            header_part = f"{customer_name} submitted hydrologic data order {request_id}. Customer type is recorded as {customer_type_cue}. The delivery method designated for this request is {delivery_method_cue}. Targeted catchment: {requested_basin}.\nRequested hydrologic parameter codes: {', '.join(requested_param_codes)}.\n"
        else:
            header_part = f"HYDROLOGIC SERVICE WORK TICKET {request_id}\nRequester: {customer_name} ({customer_type_cue})\nDispatch Mode: {delivery_method_cue}\nRequested Drainage Basin: {requested_basin}\nTarget Parameter Codes: {', '.join(requested_param_codes)}\n"

        table_rows = []
        table_rows.append("| Station ID | Station Name | Basin | Station Status | Parameter Details |")
        table_rows.append("|---|---|---|---|---|")
        for s in stations:
            cue = get_st_status_cue(s["station_status"], get_hash_int(seed, 577, sample_idx, len(table_rows)))
            param_str = "; ".join([f"{p['parameter_code']} - {p['parameter_name']} (qty: {fmt_num(p['record_count'])})" for p in s["parameters"]])
            table_rows.append(f"| {s['station_id']} | {s['station_name']} | {s['basin_name']} | {cue} | {param_str} |")

        input_text = header_part + "\n" + "Regional Station Inventory & Catalog Ledger:\n" + "\n".join(table_rows)

    elif layout_mode == 1:
        # Technical Memorandum / Running prose
        first_word = customer_name if (sample_idx % 4 == 1) else f"Water Resources Branch Memorandum regarding {request_id}"
        if first_word == customer_name:
            p1 = f"{customer_name}, acting as a {customer_type_cue}, filed hydrologic information inquiry {request_id}. Distribution is specified via {delivery_method_cue}. The scope covers the watershed designated as {requested_basin}, specifically examining parameter code(s) {', '.join(requested_param_codes)}.\n\n"
        else:
            p1 = f"{first_word}: On behalf of {customer_name}, classified under customer category {customer_type_cue}, hydrologic technicians processed data delivery order {request_id}. The transmission protocol requested is {delivery_method_cue}. Searching criteria are centered on {requested_basin} for parameter code list: {', '.join(requested_param_codes)}.\n\n"

        p2 = "Technician Station Evaluation:\n"
        for idx_s, s in enumerate(stations):
            cue = get_st_status_cue(s["station_status"], idx_s)
            p_desc = ", ".join([f"{p['parameter_code']} ({p['parameter_name']}) with {fmt_num(p['record_count'])} records" for p in s["parameters"]])
            p2 += f"Station {s['station_id']}, known as {s['station_name']}, is situated in {s['basin_name']}. Field operational status is currently {cue}. The historical inventory log indicates parameter listings: {p_desc}.\n"

        input_text = p1 + p2

    else:
        # Packet of several short documents
        doc1 = f"[DOCUMENT 1: CUSTOMER INTAKE SHEET]\nOrder Number: {request_id}\nApplicant: {customer_name}\nClient Classification: {customer_type_cue}\nTransmission Channel: {delivery_method_cue}\nRequested Basin: {requested_basin}\nRequired Parameter Codes: {', '.join(requested_param_codes)}\n"
        doc2 = "[DOCUMENT 2: FIELD STATION INVENTORY LOG]\n"
        for s in stations:
            cue = get_st_status_cue(s["station_status"], 7)
            doc2 += f"-- Station Record {s['station_id']} --\n"
            doc2 += f"Name: {s['station_name']}\nBasin Area: {s['basin_name']}\nOperational State: {cue}\nAvailable Parameters:\n"
            for p in s["parameters"]:
                doc2 += f"  * Code {p['parameter_code']}: {p['parameter_name']} [verified count: {fmt_num(p['record_count'])}]\n"
        input_text = doc1 + "\n" + doc2

    facts = {
        "request_id": request_id,
        "customer_name": customer_name,
        "customer_type": customer_type,
        "delivery_method": delivery_method,
        "requested_basin": requested_basin,
        "requested_parameter_codes": requested_param_codes,
        "stations": stations
    }

    case_id = f"d-s{seed}-t577-{sample_idx:02d}"
    return {
        "id": case_id,
        "sample_no": 577,
        "input": input_text.strip(),
        "facts": facts
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    for idx in range(args.per_task):
        case = generate_case(args.seed, idx)
        print(json.dumps(case))


if __name__ == "__main__":
    main()
