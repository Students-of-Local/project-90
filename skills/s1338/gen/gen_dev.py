import argparse
import hashlib
import json
import sys


EQUIPMENT_LIST = [
    "Ridgeline 21in Mower",
    "Stihl MS271 Chainsaw",
    "Honda HRX217 Lawnmower",
    "Toro TimeCutter 50in Zero Turn",
    "Echo SRM-225 Trimmer",
    "Husqvarna 128LD String Trimmer",
    "DeWalt DW735 Planer Engine",
    "Craftsman T110 Riding Mower",
    "Ariens Deluxe 28 Snow Blower",
    "Briggs & Stratton 5500W Generator",
    "Troy-Bilt Super Bronco Tiller",
    "Champion 3800W Inverter Generator",
]

REPAIR_LIST = [
    "Replaced carburetor and fuel line",
    "Replaced spark plug and cleaned air intake",
    "Installed new recoil starter assembly and clutch spring",
    "Overhauled top-end cylinder and fitted piston rings",
    "Replaced drive belt and sharpened cutting blades",
    "Installed new fuel filter and rebuilt governor linkage",
    "Replaced head gasket and adjusted valve clearance",
    "Mounted new starter solenoid and replaced starter drive",
    "Cleaned fuel system and installed carb overhaul kit",
    "Replaced ignition coil and gap tested flywheel",
    "Installed replacement drive pulley and idler tension spring",
    "Serviced hydraulic transmission and replaced oil filter",
]

PARTS_POOL = [
    ("CB-7733", 1),
    ("FL-2201", 2),
    ("SP-1090", 1),
    ("AF-4050", 1),
    ("RC-3312", 1),
    ("CS-8841", 2),
    ("PR-5520", 1),
    ("CY-1104", 1),
    ("BL-9011", 2),
    ("BT-3320", 1),
    ("FF-1205", 1),
    ("GV-4402", 1),
    ("HG-7014", 1),
    ("VL-8821", 2),
    ("SL-6019", 1),
    ("SD-5510", 1),
    ("IC-4490", 1),
    ("FW-3315", 1),
    ("PL-2044", 1),
    ("OF-9102", 1),
]


def get_rand(seed: int, n: int, salt: str = ""):
    h = hashlib.sha256(f"{seed}-{n}-{salt}".encode("utf-8")).hexdigest()
    return int(h, 16)


def generate_case(seed: int, n: int):
    rng = get_rand(seed, n)
    case_id = f"d-s{seed}-t1338-{n:02d}"
    sample_no = 1338

    # Number of orders: 1 to 3
    num_orders = (rng % 3) + 1
    orders = []

    for o_idx in range(num_orders):
        o_rng = get_rand(seed, n, f"order_{o_idx}")
        wo_num = 1000 + (o_rng % 8999)
        wo_id = f"WO-{wo_num}"
        eq = EQUIPMENT_LIST[(o_rng >> 4) % len(EQUIPMENT_LIST)]
        rep = REPAIR_LIST[(o_rng >> 8) % len(REPAIR_LIST)]

        # labor minutes: 30 to 240, step of 15
        min_steps = (o_rng >> 12) % 15 + 2  # 2..16 -> 30..240
        labor_mins = min_steps * 15

        # parts: 1 to 3 parts
        num_parts = (o_rng >> 16) % 3 + 1
        parts = []
        start_part_idx = (o_rng >> 20) % len(PARTS_POOL)
        for p_idx in range(num_parts):
            p_info = PARTS_POOL[(start_part_idx + p_idx) % len(PARTS_POOL)]
            # vary qty slightly
            qty = (p_info[1] + ((o_rng >> (24 + p_idx * 2)) % 2))
            parts.append({
                "part_number": p_info[0],
                "quantity": qty
            })

        orders.append({
            "work_order": wo_id,
            "equipment": eq,
            "repair": rep,
            "labor_minutes": labor_mins,
            "parts": parts
        })

    # Generate layout: 0 = table / register, 1 = prose / narrative, 2 = short document packet
    layout_type = (rng >> 2) % 3
    thousands_sep = bool((rng >> 3) & 1)

    # Build input
    if layout_type == 0:
        # Register / Table
        lines = ["SMALL ENGINE SERVICE DISPATCH & REPAIR LOG", "=" * 50]
        lines.append(f"Log Sheet: LS-{seed}{n:02d} | Station: Bay {((rng % 4) + 1)}")
        lines.append("")
        lines.append("| Work Order | Equipment | Repair Log / Action Taken | Labor Minutes | Parts Installed (Qty) |")
        lines.append("|------------|-----------|---------------------------|---------------|-----------------------|")
        for ord_data in orders:
            parts_str = "; ".join([f"{p['part_number']} (qty: {p['quantity']})" for p in ord_data["parts"]])
            mins_disp = f"{ord_data['labor_minutes']:,}" if thousands_sep and ord_data['labor_minutes'] >= 1000 else f"{ord_data['labor_minutes']}"
            lines.append(f"| {ord_data['work_order']} | {ord_data['equipment']} | {ord_data['repair']} | {mins_disp} | {parts_str} |")
        lines.append("")
        lines.append("Status: All listed jobs signed off by technician.")
        input_text = "\n".join(lines)

    elif layout_type == 1:
        # Running prose / narrative log
        paragraphs = []
        paragraphs.append(f"Daily Mechanic Shift Log - Station B-{((rng % 5) + 1)}.")
        for ord_data in orders:
            mins_disp = f"{ord_data['labor_minutes']:,}" if thousands_sep and ord_data['labor_minutes'] >= 1000 else f"{ord_data['labor_minutes']}"
            parts_phrase = ", ".join([f"{p['quantity']} unit(s) of {p['part_number']}" for p in ord_data["parts"]])
            # vary start of sentence
            if (rng % 2) == 0:
                p = (f"{ord_data['equipment']} was serviced under work order {ord_data['work_order']}. "
                     f"The technician completed the following: {ord_data['repair']}. "
                     f"A total of {mins_disp} labor minutes was clocked for the repair, "
                     f"using the following parts: {parts_phrase}.")
            else:
                p = (f"Under job ticket {ord_data['work_order']}, the shop completed maintenance on {ord_data['equipment']}. "
                     f"The work log notes: {ord_data['repair']}. "
                     f"Time logged on ticket was {mins_disp} minutes. "
                     f"Components requisitioned and fitted were {parts_phrase}.")
            paragraphs.append(p)
        input_text = "\n\n".join(paragraphs)

    else:
        # Packet of short work order slips / repair tags
        slips = []
        for ord_data in orders:
            mins_disp = f"{ord_data['labor_minutes']:,}" if thousands_sep and ord_data['labor_minutes'] >= 1000 else f"{ord_data['labor_minutes']}"
            slip_lines = [
                "--- WORK ORDER TICKET ---",
                f"Order No: {ord_data['work_order']}",
                f"Equipment ID / Model: {ord_data['equipment']}",
                f"Repair Description: {ord_data['repair']}",
                f"Labor Duration (min): {mins_disp}",
                "Parts Requisition:"
            ]
            for p in ord_data["parts"]:
                slip_lines.append(f"  - Part Number: {p['part_number']} | Quantity: {p['quantity']}")
            slip_lines.append("Technician Sign-off: Complete")
            slips.append("\n".join(slip_lines))
        input_text = "\n\n".join(slips)

    return {
        "id": case_id,
        "sample_no": sample_no,
        "input": input_text,
        "facts": {
            "orders": orders
        }
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    for n in range(args.per_task):
        case = generate_case(args.seed, n)
        print(json.dumps(case))


if __name__ == "__main__":
    main()
