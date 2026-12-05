"""Dev case generator for family s0467 (sample_no 467)."""
import argparse
import hashlib
import json
import sys

PROJECT_NAMES = [
    "Harbor Supply Co Dock Lighting",
    "Quillon Depot Panel Upgrade",
    "Crestview Elementary HVAC Feeder",
    "Beacon Logistics Warehouse Retrofit",
    "Solano Health Clinic Subpanel",
    "Pinnacle Data Center Phase 2",
    "Redwood Commons Site Power",
    "Vanguard Machine Shop Wiring",
    "Meridian Cold Storage Expansion",
    "Fairview Municipal Water Booster",
    "Ironwood Plaza Retail Fitout",
    "Trillium Bio Labs Emergency Power",
    "Oakhaven Senior Living Feeder",
    "Sierra Vista Pump House Electrical",
    "Copper Ridge Industrial Park Service",
]

ITEMS_POOL = [
    ("LED high-bay fixture", [10, 12, 16, 24], [175.0, 185.5, 210.0], 20, 20),
    ("Feeder conduit 2 in EMT", [180, 240, 300], [8.4, 9.2, 10.5], 60, 70),
    ("Panel LP-2 main breaker", [1, 2], [850.0, 940.0, 1100.0], 200, 175),
    ("GFCI receptacle", [12, 18, 24, 30], [22.35, 25.0, 28.5], 20, 20),
    ("Branch circuit breaker 20A", [10, 15, 20], [32.0, 35.5, 42.0], 20, 20),
    ("Motor starter disconnect switch", [2, 4, 6], [320.0, 410.0, 485.0], 60, 60),
    ("Copper THHN wire 500 kcmil", [350, 500, 750], [12.5, 14.0, 16.2], 380, 380),
    ("Dry-type transformer 45kVA", [1, 2], [2850.0, 3200.0], 100, 125),
    ("Emergency exit sign with battery", [6, 8, 12], [88.0, 95.0, 110.0], 15, 15),
    ("Occupancy sensor wall switch", [14, 20, 28], [48.5, 52.0, 58.0], 20, 20),
]

def prng(seed: int, n: int, salt: str = "") -> int:
    h = hashlib.sha256(f"{seed}-{n}-{salt}".encode("utf-8")).hexdigest()
    return int(h, 16)

def format_num(val, use_comma: bool) -> str:
    if isinstance(val, int):
        if use_comma and val >= 1000:
            return f"{val:,}"
        return str(val)
    if isinstance(val, float):
        rounded = round(val, 2)
        if rounded == int(rounded):
            s = f"{int(rounded)}"
        else:
            s = f"{rounded:.2f}".rstrip("0").rstrip(".")
        if use_comma and rounded >= 1000:
            parts = f"{rounded:.2f}".split(".")
            int_p = f"{int(parts[0]):,}"
            dec_p = parts[1].rstrip("0")
            return f"{int_p}.{dec_p}" if dec_p else int_p
        return s
    return str(val)

def generate_case(seed: int, n: int) -> dict:
    p_idx = (seed * 10 + n) % len(PROJECT_NAMES)
    proj_name = PROJECT_NAMES[p_idx]
    use_comma = ((seed + n) % 2 == 1)
    fmt_style = (seed + n) % 3

    num_lines = 2 + (prng(seed, n, "nlines") % 3)
    start_idx = (prng(seed, n, "start_idx")) % len(ITEMS_POOL)

    lines = []
    for i in range(num_lines):
        item_tuple = ITEMS_POOL[(start_idx + i) % len(ITEMS_POOL)]
        item_name, qty_options, cost_options, base_dwg_rt, base_code_rt = item_tuple
        d_qty = qty_options[prng(seed, n, f"dqty_{i}") % len(qty_options)]
        u_cost = cost_options[prng(seed, n, f"cost_{i}") % len(cost_options)]
        
        # vary issues
        err_mode = prng(seed, n, f"errmode_{i}") % 4
        # 0: all match/conforming, 1: qty mismatch, 2: ext error, 3: code violation
        if err_mode == 1:
            e_qty = d_qty + (5 if d_qty > 10 else 1)
            dwg_rt = base_dwg_rt
            code_rt = base_code_rt
            e_ext = round(e_qty * u_cost, 2)
        elif err_mode == 2:
            e_qty = d_qty
            dwg_rt = base_dwg_rt
            code_rt = base_code_rt
            e_ext = round(e_qty * u_cost + 50.0, 2)
        elif err_mode == 3:
            e_qty = d_qty
            dwg_rt = base_dwg_rt - 10 if base_dwg_rt > 20 else 15
            code_rt = base_code_rt
            e_ext = round(e_qty * u_cost, 2)
        else:
            e_qty = d_qty
            dwg_rt = base_dwg_rt
            code_rt = base_code_rt
            e_ext = round(e_qty * u_cost, 2)

        lines.append({
            "item": item_name,
            "drawing_qty": d_qty,
            "estimate_qty": e_qty,
            "unit_cost": u_cost,
            "estimate_extended": e_ext,
            "drawing_rating": dwg_rt,
            "code_min_rating": code_rt,
        })

    sum_ext = round(sum(l["estimate_extended"] for l in lines), 2)
    has_total_err = (prng(seed, n, "tot_err") % 3 == 0)
    if has_total_err:
        stated_total = round(sum_ext + 100.0, 2)
    else:
        stated_total = sum_ext

    # Generate document inputs in 3 distinct layouts
    fc = lambda v: format_num(v, use_comma)
    
    if fmt_style == 0:
        # Packet format: Title first, separated sections
        inp = f"Project: {proj_name}\n"
        inp += "Document Type: Electrical Drafting & Cost Review Packet\n\n"
        inp += "SECTION 1: DRAWING SCHEDULE (PLAN E-101)\n"
        for l in lines:
            inp += f"- Item: {l['item']} | Drawing Qty: {fc(l['drawing_qty'])} | Plan Rating: {l['drawing_rating']} A\n"
        inp += "\nSECTION 2: ELECTRICAL CODE MINIMUM TABLE (NEC REF)\n"
        for l in lines:
            inp += f"- Equipment: {l['item']} | Minimum Required Ampere Rating: {l['code_min_rating']} A\n"
        inp += "\nSECTION 3: CONTRACTOR COST ESTIMATE SHEET\n"
        for l in lines:
            inp += f"- Line Item: {l['item']} | Est Qty: {fc(l['estimate_qty'])} | Unit Price: ${fc(l['unit_cost'])} | Extended Total: ${fc(l['estimate_extended'])}\n"
        inp += f"Estimate Stated Total: ${fc(stated_total)}\n"
    elif fmt_style == 1:
        # Tabular / Register format: Name mid-sentence or header
        inp = f"ELECTRICAL ENGINEERING AUDIT LOG -- SITE: {proj_name}\n"
        inp += "Status: Pre-construction verification of construction drawings and vendor estimate sheet.\n\n"
        inp += "| Line Item | Drawing Count | Estimate Count | Unit Cost ($) | Extended ($) | Dwg Amp Rating | Code Min Amp |\n"
        inp += "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n"
        for l in lines:
            inp += f"| {l['item']} | {fc(l['drawing_qty'])} | {fc(l['estimate_qty'])} | {fc(l['unit_cost'])} | {fc(l['estimate_extended'])} | {l['drawing_rating']} | {l['code_min_rating']} |\n"
        inp += f"\nStated Estimate Total: ${fc(stated_total)}\n"
    else:
        # Running prose narrative with interspersed data
        inp = f"Review packet notes for the {proj_name} project. "
        inp += "Below is the review summary comparing schedule counts, estimate quantities, pricing, and regulatory code requirements.\n\n"
        for idx, l in enumerate(lines, 1):
            inp += f"{idx}. Regarding the line for {l['item']}, the construction drawing schedule shows {fc(l['drawing_qty'])} units with a rated capacity of {l['drawing_rating']} A. "
            inp += f"The electrical standard mandates a minimum code rating of {l['code_min_rating']} A. "
            inp += f"In the contractor cost estimate, quantity is listed as {fc(l['estimate_qty'])} at a unit cost of ${fc(l['unit_cost'])}, yielding an extended total of ${fc(l['estimate_extended'])}.\n"
        inp += f"The estimate sheet concludes with a stated grand total of ${fc(stated_total)}.\n"

    case_id = f"d-s{seed}-t467-{n:02d}"
    facts = {
        "project": proj_name,
        "lines": lines,
        "estimate_total_stated": stated_total
    }
    return {
        "id": case_id,
        "sample_no": 467,
        "input": inp,
        "facts": facts
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    for n in range(args.per_task):
        case = generate_case(args.seed, n)
        sys.stdout.write(json.dumps(case) + "\n")

if __name__ == "__main__":
    main()
