import argparse
import hashlib
import json
import sys

SAMPLE_NO = 1369

PROCESSES = ('welding', 'soldering', 'brazing')
CUES = {
    'welding': ('weld', 'welding', 'MIG', 'TIG'),
    'soldering': ('solder', 'soldering'),
    'brazing': ('braze', 'brazing'),
}
STATUSES = ('on_schedule', 'behind_schedule', 'ahead_of_schedule')
STATUS_CUES = {
    'on_schedule': ('on schedule', 'on track'),
    'behind_schedule': ('behind schedule', 'late'),
    'ahead_of_schedule': ('ahead of schedule', 'early'),
}
MATERIALS = (
    'Harbor Steel 4130',
    'Pine Creek 6061',
    'Red Oak Brass 260',
    'Millford Stainless 304',
    'Copperton Alloy 110',
    'Laketon Sheet 5052',
    'Ironridge Bar 1018',
    'Northbar Tube 316',
    'Silverbend Strip 360',
    'Castwell Ingot 356',
    'Quarry Sheet 1100',
    'Elmford Rod 702',
)
INT_LENGTHS = (219, 231, 243, 267, 319, 343, 367, 419, 443, 467, 519, 543)
DEC_LENGTHS = (212.5, 236.5, 248.5, 274.5, 312.5, 336.5, 348.5, 412.5, 436.5, 448.5, 512.5, 536.5)
TOLS = (1.5, 0.25, 0.75)
QTY_2 = (81, 83, 85, 87, 89, 91, 93, 95, 97)
QTY_3 = (141, 143, 145, 147, 149, 161, 163, 165, 167, 169)
PARTS = (
    'hinge lug',
    'bus strap',
    'cover clip',
    'tube saddle',
    'bracket ear',
    'flange tab',
    'link arm',
    'hood stay',
    'rail end',
    'post cap',
)
CELLS = ('north', 'south', 'east', 'west', 'inner', 'outer', 'upper', 'lower')
PREFIXES = ('WO', 'JT', 'MFG', 'SHP')
DIGIT_ALPH = '046'

TEMPLATES = (
'''CEDAR BEND FABRICATION
Drawing room issue. Blueprint for <<PART>>, cell <<CELL>>.
Projection is third-angle. Units are millimetres. This copy is the machine setter sheet.
Title block job <<JOB>>.
General note: join by <<CUE>>.
Material box: <<MAT>>.
Finished length from end to end is <<LEN>> mm.
Hold the length to plus or minus <<TOL>> mm.
Release count on the print is <<QTY>> pieces.
Planning stamp due date <<DUE>>.
The planning stamp says the job is <<STATUS>>.
Read this blueprint to determine the product instructions, the job instructions, and the specifications.
Wipe the stops and park the clamps before the first piece.
''',
'''NORTH LANTERN WORKS
Work order for the machine setter, part <<PART>>, cell <<CELL>>.
The traveler header marks the lot <<STATUS>>.
Pieces to run: <<QTY>>.
Need date on the header: <<DUE>>.
Charge labor to <<JOB>>.
Operation A calls for <<CUE>> on stock <<MAT>>.
Bring the piece to <<LEN>> mm overall.
Keep the length within plus or minus <<TOL>> mm.
Read this work order to determine the product instructions, the job instructions, and the specifications.
Deburr the ends by hand after the last piece and rack them for inspection.
''',
'''LITTLE FORK MACHINE
Production schedule posted at cell <<CELL>> for part <<PART>>.
Columns on the board: promise, pace, job, lot, then the spec strip.
Promise date <<DUE>>. The board lists that row as <<STATUS>>.
Job on the row: <<JOB>>. Lot size <<QTY>> pieces.
Spec strip under the row: <<CUE>> of <<MAT>>, nominal <<LEN>> mm, plus or minus <<TOL>> mm.
Read this production schedule to determine the product instructions, the job instructions, and the specifications.
Leave the setup tag hanging on the fixture when the shift ends.
''',
'''QUARRY LINE PRODUCTS
Blueprint revision for <<PART>>, cell <<CELL>>.
The cloud on this sheet is the controlled product specification.
Job in the revision table: <<JOB>>.
Stock called in the cloud: <<MAT>>.
Joining callout in the cloud: <<CUE>>.
Allowed variation in the cloud: plus or minus <<TOL>> mm.
Overall length in the cloud: <<LEN>> mm.
Pieces covered by the revision: <<QTY>>.
Revision status reads <<STATUS>>.
Incorporate the cloud before <<DUE>>.
Read this blueprint to determine the product instructions, the job instructions, and the specifications.
Blow dust off the fixture and check the locator faces.
''',
'''ELM STREET JOB SHOP
Work order traveler, part <<PART>>, cell <<CELL>>.
Step A: the packet is <<STATUS>>.
Step B: confirm job <<JOB>> and due date <<DUE>>.
Step C: stage <<QTY>> pieces of <<MAT>>.
Step D: run <<CUE>>.
Step E: finish at <<LEN>> mm and hold plus or minus <<TOL>> mm.
Read this work order to determine the product instructions, the job instructions, and the specifications.
Oil the clamps lightly and keep the packing slip with the lot.
''',
'''WEST RIDGE CELL
Dispatch copy of the production schedule for <<PART>> at cell <<CELL>>.
Dispatch marks the window <<STATUS>>.
Window date <<DUE>>.
Job on the dispatch line <<JOB>> for <<QTY>> pieces.
Spec copied onto the dispatch line from planning: stock <<MAT>>, length <<LEN>> mm, method <<CUE>>, variation plus or minus <<TOL>> mm.
Read this production schedule to determine the product instructions, the job instructions, and the specifications.
Return the fixture key to the crib at the end of the run.
''',
'''HILLTOP FIXTURE CO
Ballooned blueprint notes for <<PART>>, area <<CELL>>.
Balloon A: produce the joint by <<CUE>>.
Balloon B: base material <<MAT>>.
Balloon C: finished length <<LEN>> mm.
Balloon D: plus or minus <<TOL>> mm on that length.
Title block: job <<JOB>>, quantity <<QTY>>, due <<DUE>>.
The corner note says <<STATUS>>.
Read this blueprint to determine the product instructions, the job instructions, and the specifications.
Sweep the booth and set the face shield on the hook before startup.
''',
'''MAPLE CUT FABRICATION
Kit folder inside the work order for <<PART>>, cell <<CELL>>.
Folder tab <<JOB>>.
The folder cover shows <<STATUS>> and the clear date <<DUE>>.
Pick <<MAT>> first.
Count in the kit: <<QTY>>.
Process line: <<CUE>>.
Inspection box on the folder: plus or minus <<TOL>> mm, then length <<LEN>> mm.
Read this work order to determine the product instructions, the job instructions, and the specifications.
Tag the bin and walk the lot to the hold shelf when the count is complete.
''',
'''LOW BARN ASSEMBLY
Shift handover drawn from the production schedule, cell <<CELL>>, part <<PART>>.
Handover calls the job <<STATUS>>.
Leave job <<JOB>> ready for the incoming crew.
Their due date is <<DUE>>.
They still need <<QTY>> finished pieces.
Copied spec: length <<LEN>> mm, plus or minus <<TOL>> mm, stock <<MAT>>, method <<CUE>>.
Read this production schedule to determine the product instructions, the job instructions, and the specifications.
The stops were clean and the clamps were free at handover.
''',
'''GLASS ROAD METALS
Controlled print cover for <<PART>> at cell <<CELL>>.
The machine setter keeps this blueprint with the packet until the lot closes.
The cover states the allowed variation as plus or minus <<TOL>> mm and the finished length as <<LEN>> mm.
The lot size on the cover is <<QTY>> and the base stock is <<MAT>>.
The joining method shown there is <<CUE>>, due <<DUE>>, and the timing line reads <<STATUS>>.
The print job is <<JOB>>.
Read this blueprint to determine the product instructions, the job instructions, and the specifications.
Close the booth curtain after the last piece of the day.
''',
)


def mix(seed, n, k):
    base = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    return hashlib.sha256(base + ('-%s' % k).encode()).digest()


def shake(seed, n, k):
    return int.from_bytes(mix(seed, n, k)[:8], 'big')


def canon(value):
    if isinstance(value, float):
        return json.dumps(value)
    return str(value)


def alpha_words(text):
    words = []
    buf = []
    for ch in text:
        if ch.isalpha():
            buf.append(ch)
        else:
            if buf:
                words.append(''.join(buf))
                buf = []
    if buf:
        words.append(''.join(buf))
    return words


def phrase_count(text, phrase):
    words = alpha_words(text)
    parts = phrase.split(' ')
    size = len(parts)
    count = 0
    limit = len(words) - size + 1
    for i in range(limit):
        if words[i:i + size] == parts:
            count += 1
    return count


def number_tokens(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            j = i
            while j < n and text[j].isdigit():
                j += 1
            if j + 1 < n and text[j] == '.' and text[j + 1].isdigit():
                j += 1
                while j < n and text[j].isdigit():
                    j += 1
            out.append(text[i:j])
            i = j
        else:
            i += 1
    return out


def occ(text, snippet):
    count = 0
    start = 0
    while True:
        i = text.find(snippet, start)
        if i < 0:
            return count
        before = text[i - 1] if i else ''
        after_at = i + len(snippet)
        after = text[after_at] if after_at < len(text) else ''
        if (not before.isalnum()) and (not after.isalnum()):
            count += 1
        start = i + 1


def isolated(tokens, wanted):
    if tokens.count(wanted) != 1:
        return False
    for tok in tokens:
        if tok != wanted and (wanted in tok or tok in wanted):
            return False
    return True


def render(index, fields):
    text = TEMPLATES[index]
    for key, value in fields.items():
        text = text.replace('<<' + key + '>>', value)
    lines = [line.rstrip() for line in text.strip().splitlines()]
    return '\n'.join(lines) + '\n'


def facts_ok(text, length_s, tol_s, qty_s, job, due, mat, cue, status_cue):
    if '<<' in text or '>>' in text:
        return False
    if occ(text, job) != 1 or occ(text, mat) != 1 or occ(text, due) != 1:
        return False
    if phrase_count(text, cue) != 1 or phrase_count(text, status_cue) != 1:
        return False
    for cues in CUES.values():
        for other in cues:
            if other != cue and phrase_count(text, other):
                return False
    for cues in STATUS_CUES.values():
        for other in cues:
            if other != status_cue and phrase_count(text, other):
                return False
    tokens = number_tokens(text)
    return isolated(tokens, length_s) and isolated(tokens, tol_s) and isolated(tokens, qty_s)


def build_row(seed, i):
    process = PROCESSES[(shake(seed, i, 1) + i) % 3]
    status = STATUSES[(shake(seed, i, 2) + (2 * i)) % 3]
    cue = CUES[process][shake(seed, i, 3) % len(CUES[process])]
    status_cue = STATUS_CUES[status][shake(seed, i, 4) % len(STATUS_CUES[status])]
    part = PARTS[shake(seed, i, 5) % len(PARTS)]
    cell = CELLS[shake(seed, i, 6) % len(CELLS)]
    tol = TOLS[i % 3]
    length_pool = INT_LENGTHS if i % 2 == 0 else DEC_LENGTHS
    qty_pool = QTY_2 if i % 2 == 0 else QTY_3
    found = None
    for attempt in range(37):
        if attempt < 36:
            k = 20 + (attempt * 16)
            length = length_pool[shake(seed, i, k) % len(length_pool)]
            qty = qty_pool[shake(seed, i, k + 1) % len(qty_pool)]
            prefix = PREFIXES[shake(seed, i, k + 2) % len(PREFIXES)]
            digits = ''.join(DIGIT_ALPH[shake(seed, i, k + 3 + t) % 3] for t in range(6))
            job = prefix + '-' + digits
            year = 2026 + (shake(seed, i, k + 9) % 2)
            month = 1 + (shake(seed, i, k + 10) % 12)
            day = 1 + (shake(seed, i, k + 11) % 28)
            due = f'{year:04d}-{month:02d}-{day:02d}'
            mat = MATERIALS[shake(seed, i, k + 12) % len(MATERIALS)]
        else:
            length = length_pool[i % len(length_pool)]
            qty = qty_pool[i % len(qty_pool)]
            job = 'WO-464600'
            due = '2026-08-18'
            mat = MATERIALS[i % len(MATERIALS)]
        length_s = canon(length)
        tol_s = canon(tol)
        qty_s = canon(qty)
        text = render(i % 10, {
            'PART': part,
            'CELL': cell,
            'JOB': job,
            'CUE': cue,
            'MAT': mat,
            'LEN': length_s,
            'TOL': tol_s,
            'QTY': qty_s,
            'DUE': due,
            'STATUS': status_cue,
        })
        if facts_ok(text, length_s, tol_s, qty_s, job, due, mat, cue, status_cue):
            found = (text, job, mat, length, qty, due)
            break
    if found is None:
        raise RuntimeError('no valid document for row ' + str(i))
    text, job, mat, length, qty, due = found
    facts = {
        'job_id': job,
        'process': process,
        'base_material': mat,
        'part_length_mm': length,
        'tolerance_mm': tol,
        'quantity': qty,
        'due_date': due,
        'schedule_status': status,
    }
    return {
        'id': f'v-t1369-{i:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args(argv)
    if args.per_task < 1:
        sys.stderr.write('per-task must be positive\n')
        sys.exit(2)
    for i in range(args.per_task):
        row = build_row(args.seed, i)
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + '\n')


if __name__ == '__main__':
    main()
