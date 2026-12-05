import argparse
import hashlib
import json


def get_hash(seed, n, extra=""):
    return hashlib.sha256(f"{seed}-{n}-{extra}".encode("utf-8")).hexdigest()


def gen_case(seed, idx):
    h = get_hash(seed, idx, "main")
    h_val = int(h[:8], 16)

    batch_num = 1000 + (h_val % 8900) + idx * 7
    form_batch = f"ITF-{batch_num}"

    # Item codes
    items_pool = [
        ("BRG-204", 4.50, 20),
        ("SHF-310", 12.00, 10),
        ("VLV-88", 31.25, 6),
        ("PMP-105", 85.00, 5),
        ("GKT-44", 2.75, 50),
        ("BLT-12", 1.50, 40),
        ("MTR-50", 140.00, 4),
        ("SNS-90", 22.50, 15),
    ]

    # Pick 2 or 3 items
    n_items = 2 if (h_val % 2 == 0) else 3
    item_start = (h_val >> 4) % len(items_pool)
    chosen_items = []
    for i in range(n_items):
        it = items_pool[(item_start + i) % len(items_pool)]
        chosen_items.append({
            "item_code": it[0],
            "unit_cost": it[1],
            "reorder_point": it[2]
        })

    # Locations across raw_materials, work_in_process, finished_goods
    loc_pool = [
        ("Central Stores Bay 1", "raw_materials", ["Raw Materials", "RM", "raw stock"]),
        ("Dock Store", "raw_materials", ["raw stock", "Raw Materials", "RM"]),
        ("Annex Rack A", "raw_materials", ["RM", "raw stock", "Raw Materials"]),
        ("Assembly Cell 1", "work_in_process", ["WIP", "Work in Process", "work-in-process"]),
        ("Line 2 Cell", "work_in_process", ["Work in Process", "work-in-process", "WIP"]),
        ("Subassembly Bench 3", "work_in_process", ["work-in-process", "WIP", "Work in Process"]),
        ("Packaging Cage", "finished_goods", ["Finished Goods", "FG", "finished stock"]),
        ("Shipping Depot Bay", "finished_goods", ["FG", "finished stock", "Finished Goods"]),
        ("Outbound Bay 4", "finished_goods", ["finished stock", "Finished Goods", "FG"]),
    ]

    rm_loc = loc_pool[(h_val % 3)]
    wip_loc = loc_pool[3 + ((h_val >> 2) % 3)]
    fg_loc = loc_pool[6 + ((h_val >> 5) % 3)]
    chosen_locs_meta = [rm_loc, wip_loc, fg_loc]

    # Maybe add a 4th location (another RM or WIP)
    if (h_val >> 8) % 2 == 1:
        extra_loc = loc_pool[((h_val % 3) + 1) % 3]
        chosen_locs_meta.append(extra_loc)

    locations_fact = []
    for loc in chosen_locs_meta:
        locations_fact.append({
            "location": loc[0],
            "account_class": loc[1]
        })

    # Balances
    balances_fact = []
    # Item 0 at RM
    b0 = 80 + (h_val % 40)  # e.g., 80..119
    balances_fact.append({
        "item_code": chosen_items[0]["item_code"],
        "location": rm_loc[0],
        "on_hand": b0
    })
    # Item 1 at WIP
    b1 = 15 + ((h_val >> 3) % 20)
    balances_fact.append({
        "item_code": chosen_items[1]["item_code"],
        "location": wip_loc[0],
        "on_hand": b1
    })
    if n_items == 3:
        b2 = 30 + ((h_val >> 6) % 30)
        balances_fact.append({
            "item_code": chosen_items[2]["item_code"],
            "location": rm_loc[0],
            "on_hand": b2
        })

    # Movements
    movements_fact = []
    # Move 1: Item 0 from RM to WIP (posted, maybe journal_entry)
    q1 = b0 - chosen_items[0]["reorder_point"] + 5  # leaves it below reorder point!
    movements_fact.append({
        "move_ref": "T-01",
        "item_code": chosen_items[0]["item_code"],
        "from_location": rm_loc[0],
        "to_location": wip_loc[0],
        "qty": q1
    })
    # Move 2: Item 1 from WIP to FG (short stock hold! qty > b1)
    q2 = b1 + 10
    movements_fact.append({
        "move_ref": "T-02",
        "item_code": chosen_items[1]["item_code"],
        "from_location": wip_loc[0],
        "to_location": fg_loc[0],
        "qty": q2
    })
    # Move 3: Item 1 from WIP to FG (valid, posted)
    q3 = b1 - 2
    movements_fact.append({
        "move_ref": "T-03",
        "item_code": chosen_items[1]["item_code"],
        "from_location": wip_loc[0],
        "to_location": fg_loc[0],
        "qty": q3
    })
    # Move 4: If 4th loc exists and is RM, same-class move (location_change_only)
    if len(chosen_locs_meta) == 4:
        movements_fact.append({
            "move_ref": "T-04",
            "item_code": chosen_items[0]["item_code"],
            "from_location": rm_loc[0],
            "to_location": chosen_locs_meta[3][0],
            "qty": 2
        })

    facts = {
        "form_batch": form_batch,
        "items": chosen_items,
        "locations": locations_fact,
        "balances": balances_fact,
        "movements": movements_fact
    }

    # Format input with surface variation
    # Layout style: 0 = Tabular/Register, 1 = Running prose memo, 2 = Packet / Sectioned work order
    layout = (idx + seed) % 3

    # Determine cue phrases
    def get_cue(loc_meta):
        cues = loc_meta[2]
        return cues[(h_val + idx) % len(cues)]

    # Thousands format toggle
    use_comma = ((idx + seed) % 2 == 1)
    def fmt_num(val):
        if isinstance(val, float):
            return f"{val:.2f}"
        if use_comma and val >= 1000:
            return f"{val:,}"
        return str(val)

    # Cost label
    cost_label = "standard unit cost" if (idx % 2 == 0) else "unit cost"
    qty_label = "qty" if (idx % 2 == 0) else "quantity"

    if layout == 0:
        # Register / Table
        lines = []
        lines.append(f"INTERNAL INVENTORY TRANSFER SYSTEM - BATCH REGISTER: {form_batch}")
        lines.append("Monitor in-house inventory movement and complete inventory transfer forms for bookkeeping purposes.")
        lines.append("")
        lines.append("--- ITEM MASTER SPECIFICATIONS ---")
        lines.append(f"Item Code | {cost_label.title()} | Reorder Point")
        for it in chosen_items:
            lines.append(f"{it['item_code']} | ${fmt_num(it['unit_cost'])} | {fmt_num(it['reorder_point'])} units")
        lines.append("")
        lines.append("--- LOCATION MASTER DIRECTORY ---")
        lines.append("Location | Inventory Account Classification")
        for loc in chosen_locs_meta:
            cue = get_cue(loc)
            lines.append(f"{loc[0]} | {cue}")
        lines.append("")
        lines.append("--- OPENING INVENTORY ON-HAND BALANCES ---")
        lines.append("Item Code | Storage Location | Starting On-Hand Count")
        for b in balances_fact:
            lines.append(f"{b['item_code']} | {b['location']} | {fmt_num(b['on_hand'])}")
        lines.append("")
        lines.append("--- IN-HOUSE STOCK MOVEMENT LOG ---")
        lines.append(f"Move Ref | Item Code | Source (From) | Destination (To) | Transfer {qty_label.title()}")
        for m in movements_fact:
            lines.append(f"{m['move_ref']} | {m['item_code']} | {m['from_location']} | {m['to_location']} | {fmt_num(m['qty'])}")
        input_text = "\n".join(lines)

    elif layout == 1:
        # Running prose memo
        lines = []
        lead_name = chosen_items[0]['item_code']
        lines.append(f"{lead_name} and related stock components are scheduled for transfer under batch authorization {form_batch}.")
        lines.append("This procurement document monitors in-house inventory movement and serves to complete inventory transfer forms for bookkeeping purposes.")
        lines.append("")
        lines.append("Item Catalog Details:")
        for it in chosen_items:
            lines.append(f"The component {it['item_code']} holds a {cost_label} of ${fmt_num(it['unit_cost'])} with a safety reorder point of {fmt_num(it['reorder_point'])} units.")
        lines.append("")
        lines.append("Storage Locations and Bookkeeping Accounts:")
        for loc in chosen_locs_meta:
            cue = get_cue(loc)
            lines.append(f"Storage facility {loc[0]} is classified under the {cue} account.")
        lines.append("")
        lines.append("Starting Balances:")
        for b in balances_fact:
            lines.append(f"Initial balance verification records {fmt_num(b['on_hand'])} units of {b['item_code']} on hand at {b['location']}.")
        lines.append("")
        lines.append("Scheduled Internal Moves:")
        for m in movements_fact:
            lines.append(f"Transfer ticket {m['move_ref']} requests moving {fmt_num(m['qty'])} of {m['item_code']} from {m['from_location']} to {m['to_location']}.")
        input_text = "\n".join(lines)

    else:
        # Packet of several short documents
        lines = []
        lines.append(f"[DOCUMENT PACKET - PROCUREMENT & TRANSFER OPERATIONS - {form_batch}]")
        lines.append("Purpose: Monitor in-house inventory movement and complete inventory transfer forms for bookkeeping purposes.")
        lines.append("")
        lines.append("SECTION 1: ITEM & REORDER MASTER")
        for it in chosen_items:
            lines.append(f"* Part: {it['item_code']} | Cost: ${fmt_num(it['unit_cost'])} | Reorder Level: {fmt_num(it['reorder_point'])}")
        lines.append("")
        lines.append("SECTION 2: WAREHOUSE & SHOP LOCATION REGISTER")
        for loc in chosen_locs_meta:
            cue = get_cue(loc)
            lines.append(f"* Facility: {loc[0]} [Bookkeeping Designation: {cue}]")
        lines.append("")
        lines.append("SECTION 3: OPENING STOCK ON HAND REPORT")
        for b in balances_fact:
            lines.append(f"* Recorded Count: {b['item_code']} at {b['location']} = {fmt_num(b['on_hand'])} units on hand.")
        lines.append("")
        lines.append("SECTION 4: IN-HOUSE TRANSFER REQUEST SLIPS")
        for m in movements_fact:
            lines.append(f"* Movement Ref {m['move_ref']}: Relocate {fmt_num(m['qty'])} units of {m['item_code']} leaving {m['from_location']} arriving at {m['to_location']}.")
        input_text = "\n".join(lines)

    return {
        "id": f"d-s{seed}-t1074-{idx:02d}",
        "sample_no": 1074,
        "input": input_text,
        "facts": facts
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, required=True)
    args = parser.parse_args()

    for idx in range(args.per_task):
        case = gen_case(args.seed, idx)
        print(json.dumps(case))


if __name__ == "__main__":
    main()
