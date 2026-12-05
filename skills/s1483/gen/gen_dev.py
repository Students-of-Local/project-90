#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

AIRCRAFT_MODELS = [
    "Boeing 737-800BCF",
    "Airbus A330-200F",
    "Boeing 777F",
    "Airbus A321P2F",
    "ATR 72-600F",
    "Harbor Freighter 300",
    "Falcon Express 400",
    "Boeing 747-400ERF",
    "McDonnell Douglas MD-11F",
    "Bombardier CRJ-200SF",
]

COMPARTMENT_NAMES = [
    ["Forward Hold 1", "Aft Hold 2", "Bulk Compartment 5"],
    ["Compartment A1", "Compartment B2", "Compartment C3"],
    ["Main Deck Cargo 1", "Lower Cargo Fwd", "Lower Cargo Aft"],
    ["Compartment F1", "Compartment R1"],
    ["Zone A", "Zone B", "Zone C", "Zone D"],
    ["Bay 101", "Bay 102", "Bay 103"],
]

CARGO_DESCRIPTIONS = [
    "Automotive Spare Parts",
    "Medical Supplies",
    "Electronic Components",
    "Perishable Produce",
    "Industrial Machinery",
    "Textiles & Apparel",
    "Diplomatic Mail",
    "Lithium Batteries (UN3480)",
    "Aerospace Tooling",
    "Pharmaceuticals",
]


def pseudo_random(seed_val, n, index):
    h = hashlib.sha256(f"{seed_val}-{n}-{index}".encode()).hexdigest()
    return int(h, 16)


def format_num(val, use_comma):
    if isinstance(val, float):
        # check if integer
        if val.is_integer():
            val = int(val)
    if use_comma and isinstance(val, int) and val >= 1000:
        return f"{val:,}"
    elif use_comma and isinstance(val, float) and val >= 1000:
        return f"{val:,.1f}"
    elif isinstance(val, float):
        return f"{val:.1f}"
    return str(val)


def generate_case(seed, task_no, per_task_idx):
    h_val = pseudo_random(seed, per_task_idx, 0)
    
    aircraft = AIRCRAFT_MODELS[(h_val + seed * 3 + per_task_idx) % len(AIRCRAFT_MODELS)]
    comp_set = COMPARTMENT_NAMES[(h_val // 10 + seed + per_task_idx) % len(COMPARTMENT_NAMES)]
    
    # Generate compartments
    compartments = []
    for c_idx, c_name in enumerate(comp_set):
        r_limit = 2000 + ((pseudo_random(seed, per_task_idx, 10 + c_idx) % 25) * 200)
        
        # Generate piece weights
        num_pieces = 1 + (pseudo_random(seed, per_task_idx, 20 + c_idx) % 3)
        pieces = []
        
        # Sometimes create over limit, sometimes under, sometimes equal
        outcome_type = (pseudo_random(seed, per_task_idx, 30 + c_idx)) % 3
        
        if outcome_type == 0:  # strictly under
            target_total = r_limit - 50 - (pseudo_random(seed, per_task_idx, 40 + c_idx) % 400)
        elif outcome_type == 1:  # over
            target_total = r_limit + 30 + (pseudo_random(seed, per_task_idx, 40 + c_idx) % 500)
        else:  # could be under, near or exact
            if (pseudo_random(seed, per_task_idx, 50 + c_idx) % 2) == 0:
                target_total = r_limit  # exact boundary
            else:
                target_total = r_limit - 150
                
        if num_pieces == 1:
            pieces.append(float(target_total))
        elif num_pieces == 2:
            p1 = round(target_total * 0.45, 1)
            p2 = round(target_total - p1, 1)
            pieces.extend([p1, p2])
        else:
            p1 = round(target_total * 0.3, 1)
            p2 = round(target_total * 0.35, 1)
            p3 = round(target_total - p1 - p2, 1)
            pieces.extend([p1, p2, p3])
            
        # Clean up .0 if float integer
        pieces_clean = [int(p) if isinstance(p, float) and p.is_integer() else p for p in pieces]
        limit_clean = int(r_limit) if isinstance(r_limit, float) and r_limit.is_integer() else r_limit
        
        compartments.append({
            "name": c_name,
            "limit_kg": limit_clean,
            "piece_weights_kg": pieces_clean
        })

    # Determine layout and styling
    layout_mode = (seed + per_task_idx) % 3
    use_comma = ((seed * 7 + per_task_idx) % 2) == 0
    use_abbr = ((seed * 5 + per_task_idx) % 2) == 0
    aircraft_first = ((seed * 3 + per_task_idx) % 2) == 0
    
    unit_str = "kg" if use_abbr else "kilograms"
    limit_lbl = "Max Weight" if use_abbr else "Maximum Permitted Weight Limit"
    qty_lbl = "Qty" if use_abbr else "Quantity"
    cargo_lbl = "Load Manifest" if use_abbr else "Cargo Load Register"
    chart_lbl = "Weight Chart" if use_abbr else "Compartment Weight Limits Schedule"
    
    # Build manifest pieces list
    manifest_items = []
    piece_seq = 1
    for c in compartments:
        for p_wt in c["piece_weights_kg"]:
            awb_suffix = 1000 + (pseudo_random(seed, per_task_idx, 100 + piece_seq) % 8999)
            desc = CARGO_DESCRIPTIONS[(piece_seq + seed + per_task_idx) % len(CARGO_DESCRIPTIONS)]
            manifest_items.append({
                "item_no": f"AWB-{awb_suffix}",
                "desc": desc,
                "compartment": c["name"],
                "weight": p_wt
            })
            piece_seq += 1
            
    # Generate document input text based on layout
    if layout_mode == 0:
        # Table / Register layout
        chart_table_lines = [f"{chart_lbl} [Ref: WBL-2024-C]:"]
        chart_table_lines.append(f"| Compartment Name | {limit_lbl} ({unit_str}) |")
        chart_table_lines.append("|---|---|")
        for c in compartments:
            chart_table_lines.append(f"| {c['name']} | {format_num(c['limit_kg'], use_comma)} |")
            
        manifest_table_lines = [f"{cargo_lbl}:"]
        manifest_table_lines.append(f"| Piece ID | Description | Assigned Location | Weight ({unit_str}) |")
        manifest_table_lines.append("|---|---|---|---|")
        for item in manifest_items:
            manifest_table_lines.append(f"| {item['item_no']} | {item['desc']} | {item['compartment']} | {format_num(item['weight'], use_comma)} |")
            
        if aircraft_first:
            doc_text = f"{aircraft} - Cargo Loading & Dispatch Operations\n\n" + \
                       "\n".join(chart_table_lines) + "\n\n" + \
                       "\n".join(manifest_table_lines) + \
                       "\n\nEnd of Dispatch Package."
        else:
            doc_text = f"Flight Dispatch and Trim Sheet for {aircraft}\n\n" + \
                       "\n".join(manifest_table_lines) + "\n\n" + \
                       "\n".join(chart_table_lines) + \
                       "\n\nSupervised and cleared for departure."
                       
    elif layout_mode == 1:
        # Running prose / narrative layout
        if aircraft_first:
            intro = f"{aircraft} cargo load report filed by ground operations supervisor." 
        else:
            intro = f"Ground operations flight clearance package for aircraft {aircraft}."
            
        chart_prose = []
        for c in compartments:
            chart_prose.append(f"The compartment {c['name']} has an established structural limit of {format_num(c['limit_kg'], use_comma)} {unit_str}.")
            
        manifest_prose = []
        for item in manifest_items:
            manifest_prose.append(f"Consignment {item['item_no']} ({item['desc']}) weighing {format_num(item['weight'], use_comma)} {unit_str} is stowed in {item['compartment']}.")
            
        doc_text = f"{intro}\n\nWeight and Balance Reference Data:\n" + " ".join(chart_prose) + \
                   "\n\nCargo Manifest Summary:\n" + " ".join(manifest_prose) + \
                   "\nPlease reconcile compartment actuals against certified capacities."
                   
    else:
        # Packet of short documents / memos
        lines = []
        if aircraft_first:
            lines.append(f"{aircraft} Operations Package")
            lines.append("========================================")
        else:
            lines.append("DOCUMENT PACKET: FLIGHT CARGO SUPERVISION")
            lines.append(f"Assigned Aircraft Type: {aircraft}")
            lines.append("========================================")
            
        lines.append("")
        lines.append(f"[DOCUMENT 1: CERTIFIED COMPARTMENT WEIGHT SCHEDULE - {chart_lbl.upper()}]")
        for c in compartments:
            lines.append(f"* Station / Hold: {c['name']} | Maximum Allowable: {format_num(c['limit_kg'], use_comma)} {unit_str}")
            
        lines.append("")
        lines.append(f"[DOCUMENT 2: WAREHOUSE OUTBOUND LOAD TALLY - {cargo_lbl.upper()}]")
        lines.append(f"Tracking Code / Commodity / Target Bay / Net Weight ({unit_str}):")
        for item in manifest_items:
            lines.append(f"- {item['item_no']} // {item['desc']} // {item['compartment']} // {format_num(item['weight'], use_comma)} {unit_str}")
            
        lines.append("")
        lines.append("Station note: Ensure all holds comply with certified limits before pushback.")
        doc_text = "\n".join(lines)

    facts = {
        "aircraft": aircraft,
        "compartments": compartments
    }
    
    case_id = f"d-s{seed}-t1483-{per_task_idx:02d}"
    
    return {
        "id": case_id,
        "sample_no": 1483,
        "input": doc_text,
        "facts": facts
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    for i in range(args.per_task):
        case = generate_case(args.seed, 1483, i)
        print(json.dumps(case, ensure_ascii=False))


if __name__ == "__main__":
    main()
