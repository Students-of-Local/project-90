import argparse, hashlib, json

def dg(seed, n, salt):
    return hashlib.sha256(f"{seed}-{n}-{salt}".encode()).digest()

def fmt_int(x):
    return f"{x:,}"

def fmt_money(x):
    return "$" + f"{x:,.2f}"

items = [
    ("LED high-bay fixture", 20, 20),
    ("Feeder conduit 2 in EMT", 60, 70),
    ("Panel LP-2 main breaker", 200, 175),
    ("GFCI receptacle", 20, 20),
    ("Emergency egress luminaire", 20, 20),
    ("Branch circuit conduit 3/4 in", 60, 60),
    ("Distribution panelboard 400 A", 400, 350),
    ("Receptacle 20 A duplex", 20, 20),
    ("Fire alarm initiating loop", 30, 40),
    ("Junction box 4 in square", 50, 50),
]
adjs = ["Harbor", "Quillon", "Northgate", "Cedar", "Larkspur", "Ironwood", "Meadow", "Stonebridge", "Copper", "Willow", "Granite", "Silver"]
nouns = ["Depot", "Supply Co", "Dock", "Panel", "Yard", "Station", "Works", "Terminal", "Complex", "Annex", "Plant", "Center"]
sufs = ["Lighting", "Upgrade", "Retrofit", "Expansion", "Repair", "Fit-Out", "Service", "Renewal", "Conversion", "Assessment"]

def make_facts(seed, n, i):
    a = adjs[(i * 7 + int.from_bytes(dg(seed, n, 'a')[:4], 'big')) % len(adjs)]
    b = nouns[(i * 11 + int.from_bytes(dg(seed, n, 'b')[:4], 'big')) % len(nouns)]
    c = sufs[(i * 13 + int.from_bytes(dg(seed, n, 'c')[:4], 'big')) % len(sufs)]
    project = f"{a} {b} {c}"
    count = 2 + int.from_bytes(dg(seed, n, 'cnt')[:4], 'big') % 2
    lines = []
    used = set()
    for j in range(count):
        k = (i * 17 + j * 23 + int.from_bytes(dg(seed, n, f'it{j}')[:4], 'big')) % len(items)
        while items[k][0] in used:
            k = (k + 1) % len(items)
        used.add(items[k][0])
        item, bdraw, bcode = items[k]
        dq = 1 + int.from_bytes(dg(seed, n, f'dq{i}{j}')[:4], 'big') % 400
        mode = (i + j) % 5
        if mode == 0:
            eq = dq
        elif mode == 1:
            eq = dq + 1
        elif mode == 2:
            eq = max(1, dq - 1)
        else:
            eq = dq + (2 if j % 2 else -2)
        if eq < 1:
            eq = 1
        uc = round(1 + (int.from_bytes(dg(seed, n, f'uc{i}{j}')[:4], 'big') % 100000) / 100, 2)
        base = round(eq * uc, 2)
        em = (i * 3 + j) % 6
        if em == 0:
            ext = base
        elif em == 1:
            ext = round(base + 0.01, 2)
        elif em == 2:
            ext = round(base - 0.01, 2)
        elif em == 3:
            ext = round(base + 1.0, 2)
        elif em == 4:
            ext = round(base - 1.0, 2)
        else:
            ext = round(base + 0.5, 2)
        if ext < 0:
            ext = 0.0
        lines.append({
            "item": item,
            "drawing_qty": dq,
            "estimate_qty": eq,
            "unit_cost": uc,
            "estimate_extended": ext,
            "drawing_rating": bdraw,
            "code_min_rating": bcode,
        })
    tm = i % 5
    s = round(sum(l['estimate_extended'] for l in lines), 2)
    if tm == 0:
        total = s
    elif tm == 1:
        total = round(s + 0.01, 2)
    elif tm == 2:
        total = round(s - 0.01, 2)
    elif tm == 3:
        total = round(s + 1.0, 2)
    else:
        total = round(s - 1.0, 2)
    if total < 0:
        total = 0.0
    return {"project": project, "lines": lines, "estimate_total_stated": total}

configs = [
    {"pre": "Packet title", "draw_h": "DRAWING SCHEDULE", "est_h": "COST ESTIMATE", "code_h": "CODE TABLE EXCERPT", "total_lbl": "TOTAL", "order": ["draw", "est", "code", "total"], "style": "table"},
    {"pre": "Project record", "draw_h": "Drawing quantities", "est_h": "Estimate lines", "code_h": "Code reference", "total_lbl": "Estimate total:", "order": ["code", "draw", "est", "total"], "style": "list"},
    {"pre": "Review file", "draw_h": "Drawing takeoff", "est_h": "Estimate sheet", "code_h": "Code minimums", "total_lbl": "Total proposed", "order": ["est", "draw", "code", "total"], "style": "table"},
    {"pre": "Field packet", "draw_h": "Completed drawing schedule", "est_h": "Contractor estimate", "code_h": "Reference code minimums", "total_lbl": "Bottom line total:", "order": ["code", "est", "draw", "total"], "style": "list"},
    {"pre": "Project file", "draw_h": "Schedule of quantities (drawing)", "est_h": "Cost proposal", "code_h": "Regulatory excerpt", "total_lbl": "Total proposed:", "order": ["draw", "code", "est", "total"], "style": "table"},
    {"pre": "Work packet", "draw_h": "Drawing index", "est_h": "Budget estimate", "code_h": "Ampacity requirements", "total_lbl": "Budget total", "order": ["est", "code", "draw", "total"], "style": "list"},
    {"pre": "Construction review", "draw_h": "Drawing quantities and ratings", "est_h": "Estimate lines", "code_h": "Code minimum ratings", "total_lbl": "Stated estimate total:", "order": ["code", "est", "draw", "total"], "style": "table"},
    {"pre": "Vendor packet", "draw_h": "Drawing takeoff", "est_h": "Vendor estimate", "code_h": "Code compliance table", "total_lbl": "Total", "order": ["est", "draw", "code", "total"], "style": "list"},
    {"pre": "Compliance file", "draw_h": "Drawing schedule", "est_h": "Cost estimate", "code_h": "Code table", "total_lbl": "Total:", "order": ["code", "draw", "est", "total"], "style": "table"},
    {"pre": "Project packet", "draw_h": "Drawing schedule", "est_h": "Estimate", "code_h": "Code excerpt", "total_lbl": "Estimate total", "order": ["draw", "est", "code", "total"], "style": "list"},
]

def render(cfg, facts):
    p = [facts['project'], cfg['pre'], ""]
    for sec in cfg['order']:
        if sec == 'draw':
            p.append(cfg['draw_h'])
            if cfg['style'] == 'table':
                p.append("Item | Qty | Rating")
                for l in facts['lines']:
                    p.append(f"{l['item']} | {fmt_int(l['drawing_qty'])} | {l['drawing_rating']} A")
            else:
                for l in facts['lines']:
                    p.append(f"{l['item']}: {fmt_int(l['drawing_qty'])} each, {l['drawing_rating']} A")
        elif sec == 'est':
            p.append(cfg['est_h'])
            if cfg['style'] == 'table':
                p.append("Item | Qty | Unit cost | Extended")
                for l in facts['lines']:
                    p.append(f"{l['item']} | {fmt_int(l['estimate_qty'])} | {fmt_money(l['unit_cost'])} | {fmt_money(l['estimate_extended'])}")
            else:
                for l in facts['lines']:
                    p.append(f"{l['item']}: {fmt_int(l['estimate_qty'])} each at {fmt_money(l['unit_cost'])}, extended {fmt_money(l['estimate_extended'])}")
        elif sec == 'code':
            p.append(cfg['code_h'])
            for l in facts['lines']:
                p.append(f"{l['item']}: minimum {l['code_min_rating']} A")
        elif sec == 'total':
            p.append(f"{cfg['total_lbl']} {fmt_money(facts['estimate_total_stated'])}")
        p.append("")
    return chr(10).join(p).strip()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    used = set()
    for i in range(args.per_task):
        facts = make_facts(args.seed, 467, i)
        base = facts['project']
        while facts['project'] in used:
            facts['project'] = base + f" Phase {i + 1}"
        used.add(facts['project'])
        cfg = configs[i % len(configs)]
        inp = render(cfg, facts)
        row = {
            "id": "v-" + dg(args.seed, i, 'id').hex()[:10] + f"-{i:02d}",
            "sample_no": 467,
            "input": inp,
            "facts": facts,
        }
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
