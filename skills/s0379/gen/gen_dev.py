import argparse
import hashlib
import json

STRUCT = {
    'steel_frame': ['steel frame', 'steel moment frame'],
    'timber_frame': ['timber frame', 'glulam'],
    'concrete_frame': ['concrete frame', 'reinforced concrete'],
    'masonry_bearing': ['masonry bearing', 'load-bearing masonry'],
}
STYPES = ['steel_frame', 'timber_frame', 'concrete_frame', 'masonry_bearing']
NAME1 = ['Harbor', 'Cedar Point', 'Millbrook', 'Lantern', 'Alder Creek', 'Westgate', 'Riverside',
         'Summit', 'Orchard', 'Foxglove', 'Quarry', 'Birchwood', 'Marlow']
NAME2 = ['Annex Hall', 'Library', 'Clinic', 'Community Center', 'Fire Station', 'Pavilion',
         'Studio Block', 'Housing Block', 'Learning Hub']
SUFFIX = ['', '', 'Phase 2', 'Addition', 'Renovation', 'Building B', 'Wing C', 'Phase 3']
MATS = ['Corten panel', 'Cedar shingle', 'Brick veneer', 'Zinc standing seam', 'Fiber cement board',
        'Terracotta tile', 'Limestone panel', 'Aluminum composite', 'Slate tile', 'Stucco']
COLORS = ['Slate Grey', 'Sand Beige', 'Forest Green', 'Charcoal', 'Warm White', 'Rust Red',
          'Midnight Blue', 'Clay Orange', 'Pearl Grey', 'Olive']
EQUIP = ['Rooftop air handler', 'Standby generator', 'Passenger elevator', 'Fire pump', 'Boiler',
         'Chiller', 'Dock leveler', 'Fume hood', 'Commercial range hood', 'Hydraulic lift',
         'Sump pump set', 'Transfer switch']
MATLAB = ['Cladding', 'Primary material', 'Exterior skin']
COLLAB = ['Finish color', 'Color finish', 'Finish colour code name']
QLAB = ['quantity', 'qty', 'units to install']
UCLAB = ['unit cost', 'cost per unit', 'unit price (est.)']
OHLAB = ['fixed overhead', 'overhead', 'OH (fixed)']
CWLAB = ['crew-weeks per unit', 'crew weeks per unit', 'crew-wks/unit']
PCLAB = ['crews in parallel', 'parallel crews', 'crews working concurrently']


def H(seed, n, tag):
    return int(hashlib.sha256(f"{seed}-{n}-{tag}".encode()).hexdigest(), 16)


def num(v, comma):
    return f"{v:,}" if comma else str(v)


def build(seed, n):
    g = lambda tag, m: H(seed, n, tag) % m
    layout = n % 3
    namefirst = (n % 2 == 0)
    st = STYPES[g('st', 4)] if n % 5 else STYPES[(n + seed) % 4]
    cue = STRUCT[st][g('cue', 2)]
    suf = SUFFIX[g('suf', len(SUFFIX))]
    name = (NAME1[g('n1', len(NAME1))] + ' ' + NAME2[g('n2', len(NAME2))] + (' ' + suf if suf else '')).strip()
    mat = MATS[g('mat', len(MATS))]
    col = COLORS[g('col', len(COLORS))]
    eq = 2 + g('eq', 8)
    uc = 800 + 50 * g('uc', 960)
    q = 1 + g('q', 40)
    oh = 1500 + 250 * g('oh', 360)
    cw = 1 + g('cw', 6)
    pc = 1 + g('pc', 5)
    facts = {
        'project_name': name, 'structure_type': st, 'primary_material': mat,
        'color_finish': col, 'equipment_count': eq, 'unit_cost_usd': uc,
        'quantity': q, 'overhead_usd': oh, 'crew_weeks_per_unit': cw, 'parallel_crews': pc,
    }
    c = g('comma', 2) == 0
    fl = 1 + g('fl', 5)
    area = 3000 + 125 * g('area', 440)
    areas = num(area, g('ac', 2) == 0)
    sh = 100 + g('sh', 90)
    date = f"2025-{1 + g('mo', 12):02d}-{1 + g('dy', 28):02d}"
    ref = 200 + g('ref', 700)
    start = g('es', 12)
    items = [EQUIP[(start + i) % 12] for i in range(eq)]
    ucs = num(uc, c)
    ohs = num(oh, c)
    dollar = g('dol', 3) != 0
    D = '$' if dollar else ''
    ml, cl, ql = MATLAB[g('ml', 3)], COLLAB[g('cl', 3)], QLAB[g('ql', 3)]
    ul, ol, wl, pl = UCLAB[g('ul', 3)], OHLAB[g('ol', 3)], CWLAB[g('wl', 3)], PCLAB[g('pl', 3)]
    v = g('var', 3)

    if layout == 0:
        if namefirst:
            head = f"{name} | Design information packet | issued {date}"
        else:
            head = f"PROJECT PACKET {ref} | Project: {name} | issued {date}"
        lines = [head, '',
                 'DESIGN SCHEDULE',
                 'Item | Description | Notes',
                 f"Structural system | {cue} | {fl} storeys, {areas} sf gross",
                 f"{ml} | {mat} | detail on sheet A-{sh}",
                 f"{cl} | {col} | sample submittal pending", '',
                 f"EQUIPMENT SCHEDULE (units listed: {eq})",
                 'Tag | Equipment']
        for i, it in enumerate(items):
            lines.append(f"EQ-{i + 1:02d} | {it}")
        lines += ['',
                  'COST LINES',
                  'Line | Basis | Amount',
                  f"Install | {ql} {q} | -",
                  f"Per-unit price | {ul} | {D}{ucs}",
                  f"Lump sum | {ol} | {D}{ohs}", '',
                  'SCHEDULE',
                  f"Production | {wl} | {cw}",
                  f"Crewing | {pl} | {pc}"]
        text = '\n'.join(lines)
    elif layout == 1:
        if namefirst:
            intro = f"{name} is a {fl}-storey building of about {areas} square feet on a {cue} system."
        else:
            intro = f"The bid packet for {name} was issued on {date}; it describes a {fl}-storey building of about {areas} square feet on a {cue} system."
        ms = [f"Exterior cladding is {mat}, finished in {col}.",
              f"The primary material is {mat} and the color finish is {col}.",
              f"Cladding: {mat}; finish color {col}."][v]
        its = ', '.join(items[:3])
        es = [f"The equipment schedule lists {eq} units, including {its}.",
              f"Equipment: {eq} units are on the equipment schedule, including {its}.",
              f"There are {eq} equipment units listed, among them {its}."][g('ev', 3)]
        cs = [f"Pricing carries a quantity of {q} units at {D}{ucs} per unit, plus {D}{ohs} in fixed overhead.",
              f"The estimate is qty {q} at a unit cost of {D}{ucs}, with overhead of {D}{ohs} added once.",
              f"{q} units are to be installed at an estimated {D}{ucs} each; fixed overhead is {D}{ohs} for the job."][g('cv', 3)]
        ss = [f"Crews need {cw} crew weeks per unit, with {pc} crews working in parallel.",
              f"Production is {cw} crew-weeks per unit across {pc} parallel crews.",
              f"Allow {cw} crew-wks per unit; the contractor will run {pc} crews at once."][g('sv', 3)]
        rest = [ms, es, cs, ss]
        k = g('rot', 4)
        rest = rest[k:] + rest[:k]
        text = intro + ' ' + ' '.join(rest)
    else:
        if namefirst:
            d1 = f"{name}: transmittal of design information, ref {ref}, dated {date}."
        else:
            d1 = f"TRANSMITTAL ref {ref} - project {name}, dated {date}. Design information follows."
        d2 = f"DESIGN NOTE\nStructural system: {cue}. {fl} storeys, {areas} sf gross."
        d3 = f"FINISH SCHEDULE (sheet A-{sh})\n{ml}: {mat}\n{cl}: {col}"
        d4 = f"EQUIPMENT LIST - {eq} units listed\n" + '\n'.join('- ' + it for it in items)
        d5 = (f"BID TAB rev B\nLine 1: {ql}: {q} installed units\nLine 2: {ul}: {D}{ucs}\n"
              f"Line 3: {ol}: {D}{ohs}\nPermit fees are excluded.")
        d6 = f"SCHEDULE NOTE\n{wl}: {cw}; {pl}: {pc}. Notice to proceed {date}."
        docs = [d2, d3, d4, d5, d6]
        k = g('rot', 5)
        docs = docs[k:] + docs[:k]
        text = '\n\n'.join([d1] + docs)
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for n in range(a.per_task):
        text, facts = build(a.seed, n)
        key = ' '.join(text.lower().split())
        t = 0
        while key in seen:
            t += 1
            text += f"\nRevision {t}"
            key = ' '.join(text.lower().split())
        seen.add(key)
        print(json.dumps({'id': f"d-s{a.seed}-t379-{n:02d}", 'sample_no': 379,
                          'input': text, 'facts': facts}))


if __name__ == '__main__':
    main()
