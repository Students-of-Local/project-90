#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

PROJECT_IDS = ["PRJ-1042", "PRJ-2819", "PRJ-3105", "PRJ-4471", "PRJ-5920", "PRJ-6314", "PRJ-7802", "PRJ-8193", "PRJ-9045", "PRJ-9921"]
PROJECT_NAMES = [
    "Blue Ridge Microwave Overhaul",
    "Lowmere Corridor Upgrade",
    "Dakota Basin LTE Expansion",
    "Sierra Summit Guyed Tower Refit",
    "Coastal Valley 5G Backhaul",
    "North Peak Radio Modernization",
    "Ironwood Fiber Interface Deployment",
    "Silver Creek Dispatch Relay",
    "Pine Grove Sector Addition",
    "Redstone Ridge Antenna Swap"
]
SITE_NAMES = [
    "Harrow Ridge Tower 7",
    "Brackett Hill Tower 3",
    "Cedar Bluffs Node B",
    "Eagle Crest Tower 12",
    "Copper Mesa Monopole",
    "Stone Mountain Station 4",
    "Bear Creek Sector A",
    "Twin Pines Lattice Tower",
    "Clearwater Mast 9",
    "Timberline Relay Station"
]
DATES = [
    "2026-02-11", "2026-03-04", "2026-04-15", "2026-05-22", "2026-06-10",
    "2026-07-18", "2026-08-09", "2026-09-25", "2026-10-14", "2026-11-03"
]

MILESTONE_POOL = [
    ("Foundation pour", "complete", 100),
    ("Guy wire tensioning", "complete", 100),
    ("Antenna mount", "in_progress", 45),
    ("Coax routing", "in_progress", 60),
    ("Microwave dish alignment", "in_progress", 75),
    ("Waveguide sweep test", "blocked", 20),
    ("Tower lighting inspection", "blocked", 10),
    ("Grounding bus installation", "not_started", 0),
    ("Battery backup commissioning", "not_started", 0),
    ("Final shelter punch list", "not_started", 0)
]

CUE_MAP = {
    "complete": ["done", "complete", "closed out"],
    "in_progress": ["in progress", "underway", "ongoing"],
    "not_started": ["not started", "pending start", "queued"],
    "blocked": ["blocked", "on hold", "waiting on parts"]
}

OPEN_ITEMS_POOL = [
    "Confirm grounding kit delivery",
    "Resolve RF sweep reflection variance on sector 2",
    "Order replacement coax surge arrestor",
    "Await local utility power drop inspection",
    "Verify torque specifications on mount brackets",
    "Schedule civil team for pad re-grading",
    "Replace damaged hybrid fiber jumper on port 4",
    "Submit tower climbing safety logs to safety lead"
]

def generate_case(seed, idx):
    h = hashlib.sha256(f"{seed}-{idx}".encode()).hexdigest()
    val = int(h[:8], 16)
    
    pid = PROJECT_IDS[(val + idx) % len(PROJECT_IDS)]
    pname = PROJECT_NAMES[(val // 3 + idx) % len(PROJECT_NAMES)]
    sname = SITE_NAMES[(val // 7 + idx) % len(SITE_NAMES)]
    rdate = DATES[(val // 11 + idx) % len(DATES)]
    
    # Select 3 distinct milestones
    m_indices = [
        (val + 0) % 2,                      # complete
        2 + ((val // 5) % 3),                # in_progress
        5 + ((val // 13) % 5)                # blocked or not_started
    ]
    
    selected_milestones = []
    for mi in m_indices:
        name, status, pct = MILESTONE_POOL[mi]
        # vary pct slightly if in_progress or blocked
        if status == "in_progress":
            pct = 30 + ((val // 17) % 50)
        elif status == "blocked":
            pct = 10 + ((val // 19) % 25)
        selected_milestones.append({"name": name, "status": status, "percent_complete": pct})
    
    # 1 or 2 open items
    num_open = 1 if (val % 2 == 0) else 2
    op1 = OPEN_ITEMS_POOL[(val + idx) % len(OPEN_ITEMS_POOL)]
    open_items = [op1]
    if num_open == 2:
        op2 = OPEN_ITEMS_POOL[(val + idx + 3) % len(OPEN_ITEMS_POOL)]
        if op2 != op1:
            open_items.append(op2)
    
    # Pick layout style: 0=table/register, 1=prose/log, 2=packet/memo
    layout_style = (idx + seed) % 3
    
    # Pick cue for each milestone
    cues = []
    for m in selected_milestones:
        c_opts = CUE_MAP[m["status"]]
        cues.append(c_opts[(val // 23 + idx) % len(c_opts)])
    
    cid = f"d-s{seed}-t1345-{idx:02d}"
    
    if layout_style == 0:
        # Table layout
        table_lines = []
        for m, cue in zip(selected_milestones, cues):
            pct_str = f"{m['percent_complete']}%"
            table_lines.append(f"| {m['name']:<30} | {cue:<15} | {pct_str:<10} |")
        milestone_block = "\n".join(table_lines)
        
        open_block = "\n".join([f"- {it}" for it in open_items])
        
        input_text = f"""TOWER FIELD PROGRESS REGISTER
Site Name: {sname}
Project ID: {pid} - {pname}
Date: {rdate}

Work Schedule and Milestone Log:
| Milestone / Task               | Status          | Completion |
|--------------------------------|-----------------|------------|
{milestone_block}

Active Issues / Open Items:
{open_block}

Technician Notes: Field crew logged 42 labor hours on site this week. Visual sweep and structural anchor check passed initial criteria."""

    elif layout_style == 1:
        # Prose log
        m_sentences = []
        for m, cue in zip(selected_milestones, cues):
            pct_str = f"{m['percent_complete']} percent"
            m_sentences.append(f"Work on {m['name']} is currently {cue} with {pct_str} completed to date.")
        prose_ms = " ".join(m_sentences)
        
        open_sentence = "Outstanding action items requiring follow-up include: " + "; ".join(open_items) + "."
        
        input_text = f"""{pname} (Job Code {pid}) progress update as of {rdate} for work conducted at {sname}. """ \
                     f"""{prose_ms} """ \
                     f"""{open_sentence} Weather conditions remained clear throughout the shift with winds under 10 knots."""

    else:
        # Multi-section memo / packet
        m_items = []
        for m, cue in zip(selected_milestones, cues):
            pct_str = f"{m['percent_complete']}%"
            m_items.append(f"* Milestone: {m['name']} | Current state: {cue} | Progress: {pct_str}")
        ms_block = "\n".join(m_items)
        
        action_lines = "\n".join([f"* Item: {oi}" for oi in open_items])
        
        input_text = f"""FIELD OPERATIONS MEMORANDUM
TO: Regional Telecommunications Manager
FROM: Lead Tower Technician
REPORT DATE: {rdate}
PROJECT: {pname} (Ref: {pid})
LOCATION: {sname}

[SECTION 1: MILESTONE STATUS]
{ms_block}

[SECTION 2: OPEN ITEMS & ROADBLOCKS]
{action_lines}

[SECTION 3: EQUIPMENT LOG]
All test meters calibrated per OEM manual. RF power meter calibration expires in 233,000 operational cycles."""

    facts = {
        "project": {
            "project_id": pid,
            "project_name": pname
        },
        "site": {
            "site_name": sname
        },
        "report_date": rdate,
        "milestones": selected_milestones,
        "open_items": open_items
    }
    
    return {
        "id": cid,
        "sample_no": 1345,
        "input": input_text,
        "facts": facts
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--per-task", type=int, default=10)
    args = parser.parse_args()

    for i in range(args.per_task):
        case = generate_case(args.seed, i)
        print(json.dumps(case))

if __name__ == "__main__":
    main()
