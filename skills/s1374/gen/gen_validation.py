import argparse
import hashlib
import json

SAMPLE_NO = 1374

JOB_NAMES = [
    "Harbor Supply Co Spring Flyer",
    "Northgate Print Shop Menu",
    "Cedar Lane Bakery Grand Opening",
    "Riverbend Hardware Weekly Circular",
    "Maple Court Dental Office Reminder",
    "Stonebridge Auto Repair Service Card",
    "Willow Park Library Reading List",
    "Foxglove Cafe Breakfast Menu",
    "Birch Street Market Sale Sheet",
    "Clearwater Vet Clinic Appointment Card",
    "Juniper Hill School Fundraiser Notice",
    "Red Barn Feed Store Price Sheet",
    "Silver Birch Salon Spring Specials",
    "Greenfield Garden Center Planting Guide",
    "Old Mill Theater Season Brochure",
    "Lakeside Marina Boat Show Program",
    "Pinecrest Pharmacy Refill Reminder",
    "Copper Kettle Diner Dinner Menu",
    "Meadowbrook Stables Riding Lesson Flyer",
    "Harborview Realty Open House Sheet",
    "Sunset Ridge Golf Club Tournament Card",
    "Blue Heron Books Author Event Notice",
    "Maple Grove Church Supper Flyer",
    "Windmill Bakery Holiday Order Form",
    "Clear Sky Auto Glass Service Reminder"
]

BLOCK_NAMES = [
    "Headline",
    "Intro",
    "Price List",
    "Sidebar Tips",
    "Footer",
    "Title",
    "Starters",
    "Mains",
    "Notes",
    "Body Copy",
    "Table",
    "Caption",
    "Schedule",
    "Contact",
    "Hours",
    "Specials",
    "Menu",
    "Details",
    "Summary",
    "Callout"
]

TEXTS = [
    "Spring Sale Starts Friday",
    "Everything in store is marked down",
    "Rakes Shovels Gloves",
    "Oil blades twice a year",
    "Open daily nine to five",
    "Dinner Menu",
    "Soup Salad Bread",
    "Pie Stew Roast",
    "Ask about allergens",
    "Grand Opening Saturday",
    "Fresh bread every morning",
    "Weekly specials inside",
    "Brush twice daily",
    "Call for an appointment",
    "Story hour at ten",
    "Free coffee with breakfast",
    "Fresh produce daily",
    "Planting guide inside",
    "Season tickets on sale",
    "Boat show this weekend",
    "Refill reminders by phone",
    "Breakfast served all day",
    "Riding lessons available",
    "Open house Sunday",
    "Tournament starts at noon",
    "Author signing at two",
    "Supper at six",
    "Holiday orders due Friday",
    "Service reminder inside",
    "Fine prints and maps"
]

CUES = {
    "enlarge": ["enlarge", "increase", "make larger"],
    "reduce": ["reduce", "shrink", "make smaller"],
    "keep": ["keep", "no change", "leave as is"]
}

def digest(seed, sample_no, i, salt):
    return hashlib.sha256(f"{seed}-{sample_no}-{i}-{salt}".encode()).digest()

def pick(seq, d, off):
    return seq[d[off] % len(seq)]

def make_facts(seed, sample_no, i):
    d = digest(seed, sample_no, i, "facts")
    job = JOB_NAMES[(i + d[0]) % len(JOB_NAMES)]
    page = 300 + d[1] % 500
    gap = 6 + d[2] % 13
    lead = 1 + d[3] % 4
    nb = 3 + d[4] % 6
    blocks = []
    for j in range(nb):
        bd = digest(seed, sample_no, i, f"block-{j}")
        name = pick(BLOCK_NAMES, bd, 0)
        text = pick(TEXTS, bd, 1)
        lines = 1 + bd[2] % 22
        size = 8 + bd[3] % 30
        change = ["enlarge", "reduce", "keep"][(i + j) % 3]
        delta = 0 if change == "keep" else 1 + bd[4] % 6
        blocks.append({
            "name": name,
            "text": text,
            "lines": lines,
            "size_pt": size,
            "change": change,
            "delta_pt": delta
        })
    return {
        "job_name": job,
        "page_depth_pt": page,
        "gap_pt": gap,
        "leading_add_pt": lead,
        "blocks": blocks
    }

def cue_for(change, d, off):
    return CUES[change][d[off] % len(CUES[change])]

def t1(f, seed, sn, i):
    lines = [
        "PREPRESS JOB TICKET",
        f"Job: {f['job_name']}",
        f"Page text depth: {f['page_depth_pt']} pt",
        f"Block gap: {f['gap_pt']} pt",
        f"Leading rule: size + {f['leading_add_pt']} pt",
        "",
        "Blocks (in order):"
    ]
    for j, b in enumerate(f["blocks"]):
        d = digest(seed, sn, i, f"t1-{j}")
        cue = cue_for(b["change"], d, 0)
        if b["change"] == "keep":
            instr = f"{cue} (0 pt)"
        else:
            instr = f"{cue} by {b['delta_pt']} pt"
        lines.append(f"{j+1}. {b['name']} | copy: {b['text']} | {b['lines']} lines | {b['size_pt']} pt | {instr}")
    return "\n".join(lines)

def t2(f, seed, sn, i):
    lines = [
        f"MEMO — {f['job_name']}",
        f"Live area height {f['page_depth_pt']} pt. Space between blocks {f['gap_pt']} pt. Add {f['leading_add_pt']} pt to point size for leading.",
        "",
        "Sequence:"
    ]
    for j, b in enumerate(f["blocks"]):
        d = digest(seed, sn, i, f"t2-{j}")
        cue = cue_for(b["change"], d, 0)
        if b["change"] == "keep":
            instr = f"{cue} 0 pt"
        else:
            instr = f"{cue} {b['delta_pt']} pt"
        lines.append(f"- {b['name']}: {b['text']}. Runs {b['lines']} lines at {b['size_pt']} pt; {instr}.")
    return "\n".join(lines)

def t3(f, seed, sn, i):
    lines = [
        f"JOB DOCKET / {f['job_name']}",
        f"Text depth {f['page_depth_pt']} pt | gutter {f['gap_pt']} pt | leading add {f['leading_add_pt']} pt",
        "Block | Copy | Lines | Size | Instruction"
    ]
    for j, b in enumerate(f["blocks"]):
        d = digest(seed, sn, i, f"t3-{j}")
        cue = cue_for(b["change"], d, 0)
        if b["change"] == "keep":
            instr = f"{cue} 0 pt"
        else:
            instr = f"{cue} {b['delta_pt']} pt"
        lines.append(f"{b['name']} | {b['text']} | {b['lines']} | {b['size_pt']} pt | {instr}")
    return "\n".join(lines)

def t4(f, seed, sn, i):
    lines = [
        "WORK ORDER",
        f"Publication: {f['job_name']}",
        f"Usable page depth: {f['page_depth_pt']} pt",
        f"Inter-block space: {f['gap_pt']} pt",
        f"Leading: point size + {f['leading_add_pt']} pt",
        "Instructions by block:"
    ]
    for j, b in enumerate(f["blocks"]):
        d = digest(seed, sn, i, f"t4-{j}")
        cue = cue_for(b["change"], d, 0)
        if b["change"] == "keep":
            instr = f"{cue} (0 pt)"
        else:
            instr = f"{cue} by {b['delta_pt']} pt"
        lines.append(f"{b['name']} — {b['text']} — {b['lines']} lines — set {b['size_pt']} pt — {instr}")
    return "\n".join(lines)

def t5(f, seed, sn, i):
    lines = [
        "From: prepress desk",
        f"Subject: {f['job_name']}",
        f"Page depth is {f['page_depth_pt']} pt, gap {f['gap_pt']} pt, leading add {f['leading_add_pt']} pt.",
        "Please key:"
    ]
    for j, b in enumerate(f["blocks"]):
        d = digest(seed, sn, i, f"t5-{j}")
        cue = cue_for(b["change"], d, 0)
        if b["change"] == "keep":
            instr = f"{cue} 0 pt"
        else:
            instr = f"{cue} {b['delta_pt']} pt"
        lines.append(f"{b['name']}: {b['text']} ({b['lines']} lines, {b['size_pt']} pt) -> {instr}")
    return "\n".join(lines)

def t6(f, seed, sn, i):
    lines = [
        "SPEC SHEET",
        f"Title: {f['job_name']}",
        f"Depth: {f['page_depth_pt']} pt",
        f"Gap: {f['gap_pt']} pt",
        f"Leading offset: {f['leading_add_pt']} pt",
        "Block specs:"
    ]
    for j, b in enumerate(f["blocks"]):
        d = digest(seed, sn, i, f"t6-{j}")
        cue = cue_for(b["change"], d, 0)
        if b["change"] == "keep":
            instr = f"{cue} 0 pt"
        else:
            instr = f"{cue} {b['delta_pt']} pt"
        lines.append(f"[{b['name']}] {b['text']} / {b['lines']} lines / {b['size_pt']} pt / {instr}")
    return "\n".join(lines)

def t7(f, seed, sn, i):
    lines = [
        "PRODUCTION LOG",
        f"Job {f['job_name']}",
        f"Page depth {f['page_depth_pt']} pt; gap {f['gap_pt']} pt; leading add {f['leading_add_pt']} pt.",
        "Entry:"
    ]
    for j, b in enumerate(f["blocks"]):
        d = digest(seed, sn, i, f"t7-{j}")
        cue = cue_for(b["change"], d, 0)
        if b["change"] == "keep":
            instr = f"{cue} 0 pt"
        else:
            instr = f"{cue} {b['delta_pt']} pt"
        lines.append(f"{b['name']} copy {b['text']}, {b['lines']} lines, {b['size_pt']} pt, {instr}.")
    return "\n".join(lines)

def t8(f, seed, sn, i):
    lines = [
        f"{f['job_name']}",
        "--- imposition ticket ---",
        f"leading add {f['leading_add_pt']} pt",
        "blocks:"
    ]
    for j, b in enumerate(f["blocks"]):
        d = digest(seed, sn, i, f"t8-{j}")
        cue = cue_for(b["change"], d, 0)
        if b["change"] == "keep":
            instr = f"{cue} 0 pt"
        else:
            instr = f"{cue} {b['delta_pt']} pt"
        lines.append(f"{b['name']} / {b['text']} / {b['lines']} / {b['size_pt']} / {instr}")
    lines.append(f"page depth {f['page_depth_pt']} pt")
    lines.append(f"gap {f['gap_pt']} pt")
    return "\n".join(lines)

def t9(f, seed, sn, i):
    lines = [
        f"JOB {f['job_name']}",
        "Instruction | Block | Copy | Lines | Size"
    ]
    for j, b in enumerate(f["blocks"]):
        d = digest(seed, sn, i, f"t9-{j}")
        cue = cue_for(b["change"], d, 0)
        if b["change"] == "keep":
            instr = f"{cue} 0 pt"
        else:
            instr = f"{cue} {b['delta_pt']} pt"
        lines.append(f"{instr} | {b['name']} | {b['text']} | {b['lines']} | {b['size_pt']} pt")
    lines.append(f"Page depth {f['page_depth_pt']} pt, gap {f['gap_pt']} pt, leading = size + {f['leading_add_pt']} pt.")
    return "\n".join(lines)

def t10(f, seed, sn, i):
    parts = [
        f"Ticket for {f['job_name']}.",
        f"The live text area is {f['page_depth_pt']} pt deep, with {f['gap_pt']} pt between blocks.",
        f"Leading is set {f['leading_add_pt']} pt above the point size.",
        "Key the following in order:"
    ]
    for j, b in enumerate(f["blocks"]):
        d = digest(seed, sn, i, f"t10-{j}")
        cue = cue_for(b["change"], d, 0)
        if b["change"] == "keep":
            instr = f"{cue} (0 pt)"
        else:
            instr = f"{cue} by {b['delta_pt']} pt"
        parts.append(f"{b['name']} ({b['text']}), {b['lines']} lines at {b['size_pt']} pt, {instr};")
    return " ".join(parts)

TEMPLATES = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", required=True)
    ap.add_argument("--per-task", type=int, required=True)
    args = ap.parse_args()
    n = args.per_task
    for sample_no in [SAMPLE_NO]:
        for i in range(n):
            facts = make_facts(args.seed, sample_no, i)
            inp = TEMPLATES[i % len(TEMPLATES)](facts, args.seed, sample_no, i)
            row_id = "v-" + hashlib.sha256(f"{args.seed}-{sample_no}-{i}-id".encode()).hexdigest()[:16]
            row = {
                "id": row_id,
                "sample_no": sample_no,
                "input": inp,
                "facts": facts
            }
            print(json.dumps(row, ensure_ascii=False))

if __name__ == "__main__":
    main()
