import argparse
import hashlib
import json

NL = chr(10)

PARTS = ['Hinge bracket', 'Door handle', 'Knob cap', 'Terminal lug', 'Clip', 'Mounting plate', 'Spacer ring', 'Cover plate', 'Retaining washer', 'Guide pin', 'Bearing sleeve', 'End cap', 'Lock tab', 'Adjuster knob', 'Pivot arm', 'Shroud', 'Bushing', 'Flange', 'Bracket', 'Collar']
CUSTOMERS = ['Harbor Supply Co', 'Larkin Hardware', 'Delmar Fixtures', 'Orrin Electric', 'Vance Tooling', 'Morrow Industrial', 'Pine & Co', 'Aster Works', 'Kestrel Supply', 'Nolan Fabrication', 'Briar Machine', 'Cobalt Parts', 'Dune Metal', 'Elm Street Tool', 'Farrow Inc', 'Gale Products', 'Holt Manufacturing', 'Ives Supply', 'Juno Works', 'Kite Industrial']
DATES = ['Tue 14 Oct', 'Fri 3 Nov', 'Mon 6 Nov', 'Wed 20 Nov', 'Thu 5 Dec', 'Mon 9 Dec', 'Fri 17 Jan', 'Tue 4 Feb', 'Thu 12 Mar', 'Wed 23 Apr']
SCHEDULES = ['PS-2231', 'PS-0877', 'PS-3140', 'PS-1192', 'PS-4058', 'PS-2765', 'PS-0931', 'PS-3388', 'PS-1520', 'PS-4099']
FINISHES = ['zinc', 'nickel', 'chrome', 'tin']
MATERIALS = ['steel', 'brass', 'aluminum', 'plastic_abs']
QTYS = [40, 90, 120, 250, 501, 750, 1200, 1800, 2500]
LENGTHS = [22, 30, 35, 40, 55, 80, 120, 150, 200]
THICKS = [2, 3, 5, 8, 12, 15]
FINISH_CUES = {'zinc': ['zinc', 'Zn'], 'nickel': ['nickel', 'Ni'], 'chrome': ['chrome', 'Cr'], 'tin': ['tin', 'Sn']}
MATERIAL_CUES = {'steel': ['steel', 'low-carbon steel'], 'brass': ['brass'], 'aluminum': ['aluminum', 'Al'], 'plastic_abs': ['ABS plastic', 'ABS']}

def digest(seed, n, salt):
    return hashlib.sha256((str(seed) + '-' + str(n) + '-' + salt).encode()).digest()

def pick(seq, d, i):
    return seq[d[i] % len(seq)]

def qty_str(q):
    return format(q, ',')

def cue(value, idx, kind):
    opts = FINISH_CUES[value] if kind == 'finish' else MATERIAL_CUES[value]
    return opts[idx % len(opts)]

def make_facts(seed, n, idx):
    d = digest(seed, n, 'facts-' + str(idx))
    sched = pick(SCHEDULES, d, 0)
    njobs = 1 + d[1] % 4
    jobs = []
    used = set()
    for j in range(njobs):
        base = 1000 + (d[2 + j * 3] % 8000)
        job_no = 'J-' + str(base + j)
        while job_no in used:
            base += 1
            job_no = 'J-' + str(base + j)
        used.add(job_no)
        part = pick(PARTS, d, 3 + j * 3)
        customer = pick(CUSTOMERS, d, 4 + j * 3)
        due = pick(DATES, d, 5 + j * 3)
        finish = FINISHES[d[6 + j * 3] % 4]
        material = MATERIALS[d[7 + j * 3] % 4]
        qty = QTYS[d[8 + j * 3] % len(QTYS)]
        length = LENGTHS[d[9 + j * 3] % len(LENGTHS)]
        thick = THICKS[d[10 + j * 3] % len(THICKS)]
        jobs.append({'job_no': job_no, 'part_name': part, 'customer': customer, 'due_date': due, 'finish': finish, 'material': material, 'qty': qty, 'length_mm': length, 'thickness_um': thick})
    if idx == 0 and jobs:
        jobs[0]['finish'] = 'zinc'
        jobs[0]['material'] = 'steel'
    if idx == 1 and jobs:
        jobs[0]['finish'] = 'nickel'
        jobs[0]['material'] = 'brass'
    return {'schedule_no': sched, 'jobs': jobs}

def t0(f, idx):
    lines = ['PRODUCTION SCHEDULE', 'Schedule No. ' + f['schedule_no'], 'Plating line 2 setup sheet', '']
    lines.append('Job | Part | Customer | Due | Finish | Base | Qty | Length mm | Thickness um')
    for j in f['jobs']:
        lines.append(j['job_no'] + ' | ' + j['part_name'] + ' | ' + j['customer'] + ' | ' + j['due_date'] + ' | ' + cue(j['finish'], idx, 'finish') + ' | ' + cue(j['material'], idx, 'material') + ' | ' + qty_str(j['qty']) + ' | ' + str(j['length_mm']) + ' | ' + str(j['thickness_um']))
    return NL.join(lines)

def t1(f, idx):
    lines = ['# plating_schedule_export', 'schedule_no,' + f['schedule_no'], 'job_no,part_name,customer,due_date,finish,material,qty,length_mm,thickness_um']
    for j in f['jobs']:
        lines.append(j['job_no'] + ',' + j['part_name'] + ',' + j['customer'] + ',' + j['due_date'] + ',' + cue(j['finish'], idx, 'finish') + ',' + cue(j['material'], idx, 'material') + ',' + str(j['qty']) + ',' + str(j['length_mm']) + ',' + str(j['thickness_um']))
    return NL.join(lines)

def t2(f, idx):
    lines = ['MEMORANDUM', 'To: Plating line operators', 'From: Production control', 'Re: Setup list for schedule ' + f['schedule_no'], '']
    for i, j in enumerate(f['jobs']):
        lines.append('Line ' + str(i + 1) + ': ' + j['job_no'] + ' / ' + j['part_name'] + ' / ' + j['customer'] + ' / need ' + j['due_date'] + ' / plate ' + cue(j['finish'], idx, 'finish') + ' over ' + cue(j['material'], idx, 'material') + ' / ' + qty_str(j['qty']) + ' pcs / ' + str(j['length_mm']) + ' mm max / ' + str(j['thickness_um']) + ' um film.')
    return NL.join(lines)

def t3(f, idx):
    lines = ['WORK ORDER PACKET', 'Schedule ' + f['schedule_no'], 'Cover: setup required before run.', '']
    for j in f['jobs']:
        lines.append('Ticket ' + j['job_no'])
        lines.append('Part: ' + j['part_name'])
        lines.append('Customer: ' + j['customer'])
        lines.append('Due: ' + j['due_date'])
        lines.append('Finish: ' + cue(j['finish'], idx, 'finish'))
        lines.append('Material: ' + cue(j['material'], idx, 'material'))
        lines.append('Quantity: ' + qty_str(j['qty']))
        lines.append('Longest dimension: ' + str(j['length_mm']) + ' mm')
        lines.append('Plating thickness: ' + str(j['thickness_um']) + ' um')
        lines.append('')
    return NL.join(lines)

def t4(f, idx):
    lines = ['PLATING REGISTER', 'Schedule ' + f['schedule_no'], 'Qty | Job | Thickness | Part | Finish | Customer | Length | Material | Due']
    for j in f['jobs']:
        lines.append(qty_str(j['qty']) + ' | ' + j['job_no'] + ' | ' + str(j['thickness_um']) + ' | ' + j['part_name'] + ' | ' + cue(j['finish'], idx, 'finish') + ' | ' + j['customer'] + ' | ' + str(j['length_mm']) + ' | ' + cue(j['material'], idx, 'material') + ' | ' + j['due_date'])
    return NL.join(lines)

def t5(f, idx):
    lines = ['Schedule ' + f['schedule_no'] + ' loading list', 'job; qty; finish; part; thickness; customer; material; length; due']
    for j in f['jobs']:
        lines.append(j['job_no'] + '; ' + qty_str(j['qty']) + '; ' + cue(j['finish'], idx, 'finish') + '; ' + j['part_name'] + '; ' + str(j['thickness_um']) + '; ' + j['customer'] + '; ' + cue(j['material'], idx, 'material') + '; ' + str(j['length_mm']) + '; ' + j['due_date'])
    return NL.join(lines)

def t6(f, idx):
    lines = ['PLATING LINE LOADING LIST', 'Schedule ' + f['schedule_no']]
    for j in f['jobs']:
        lines.append(j['job_no'] + ' - ' + j['part_name'] + ' for ' + j['customer'] + ', due ' + j['due_date'] + '; ' + cue(j['finish'], idx, 'finish') + ' over ' + cue(j['material'], idx, 'material') + '; ' + qty_str(j['qty']) + ' pcs; ' + str(j['length_mm']) + ' mm long; ' + str(j['thickness_um']) + ' um plate.')
    return NL.join(lines)

def t7(f, idx):
    lines = ['SETUP BOARD', 'Schedule ' + f['schedule_no'], 'Due | Job | Material | Qty | Customer | Thickness | Finish | Part | Length']
    for j in f['jobs']:
        lines.append(j['due_date'] + ' | ' + j['job_no'] + ' | ' + cue(j['material'], idx, 'material') + ' | ' + qty_str(j['qty']) + ' | ' + j['customer'] + ' | ' + str(j['thickness_um']) + ' | ' + cue(j['finish'], idx, 'finish') + ' | ' + j['part_name'] + ' | ' + str(j['length_mm']))
    return NL.join(lines)

def t8(f, idx):
    lines = ['SCHEDULE EXTRACT ' + f['schedule_no'], 'Routing note: confirm thickness before setup.', '', 'Job | Description | Account | Need-by | Plate | Substrate | Pieces | Max dim | Film']
    for j in f['jobs']:
        lines.append(j['job_no'] + ' | ' + j['part_name'] + ' | ' + j['customer'] + ' | ' + j['due_date'] + ' | ' + cue(j['finish'], idx, 'finish') + ' | ' + cue(j['material'], idx, 'material') + ' | ' + qty_str(j['qty']) + ' | ' + str(j['length_mm']) + ' | ' + str(j['thickness_um']))
    return NL.join(lines)

def t9(f, idx):
    lines = ['PRODUCTION CONTROL BOARD', 'Board: ' + f['schedule_no'], 'Job No | Description | Account | Need-by | Plate | Substrate | Pieces | Max dim | Film']
    for j in f['jobs']:
        lines.append(j['job_no'] + ' | ' + j['part_name'] + ' | ' + j['customer'] + ' | ' + j['due_date'] + ' | ' + cue(j['finish'], idx, 'finish') + ' | ' + cue(j['material'], idx, 'material') + ' | ' + qty_str(j['qty']) + ' | ' + str(j['length_mm']) + ' | ' + str(j['thickness_um']))
    return NL.join(lines)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', required=True)
    p.add_argument('--per-task', type=int, required=True)
    args = p.parse_args()
    n = args.per_task
    base = digest(args.seed, 0, 'template')[0] % 10
    templates = [t0, t1, t2, t3, t4, t5, t6, t7, t8, t9]
    for i in range(n):
        f = make_facts(args.seed, n, i)
        t = templates[(base + i) % 10]
        inp = t(f, i)
        row = {'id': 'v-1372-' + str(i).zfill(2), 'sample_no': 1372, 'input': inp, 'facts': f}
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
