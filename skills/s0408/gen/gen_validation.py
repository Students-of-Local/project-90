import argparse
import hashlib
import json

SAMPLE_NO = 408
DELAY_VALUES = ['none', 'minor', 'major']
DELAY_CUES = {
    'none': ['no delay', 'no delays'],
    'minor': ['minor delay', 'short delay'],
    'major': ['major delay', 'long delay']
}
WORKER_NAMES = ['Mara Voss', 'Ivo Petrov', 'Lena Ortiz', 'Tomas Reed', 'Nadia Kim', 'Owen Park', 'Sara Lind', 'Milo Hart', 'Rina Patel', 'Jonas Berg', 'Elise Moreau', 'Kai Nguyen']
MACHINE_NAMES = ['Press 2', 'CNC 04', 'Line A', 'Mill 7', 'Lathe 3', 'Pack 1', 'Weld 5', 'Drill 2']

def h(seed, n, tag):
    base = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
    return int(hashlib.sha256(base + tag.encode()).hexdigest(), 16)

def pick(seq, seed, n, tag):
    return seq[h(seed, n, tag) % len(seq)]

def unique_names(pool, count, seed, n, tag):
    used = set()
    out = []
    for i in range(count):
        idx = h(seed, n, tag + '-' + str(i)) % len(pool)
        while pool[idx] in used:
            idx = (idx + 1) % len(pool)
        used.add(pool[idx])
        out.append(pool[idx])
    return out

def make_row(seed, n):
    t = h(seed, n, 'template') % 5
    delay = DELAY_VALUES[(h(seed, 0, 'delaybase') + n) % len(DELAY_VALUES)]
    cue = pick(DELAY_CUES[delay], seed, n, 'cue')
    nw = 3 + h(seed, n, 'nw') % 3
    nm = 2 + h(seed, n, 'nm') % 3
    wnames = unique_names(WORKER_NAMES, nw, seed, n, 'w')
    mnames = unique_names(MACHINE_NAMES, nm, seed, n, 'm')
    workers = []
    for i, w in enumerate(wnames):
        workers.append({'name': w, 'units_per_shift': 20 + h(seed, n, 'u-' + str(i)) % 180})
    machines = []
    for i, m in enumerate(mnames):
        machines.append({'name': m, 'capacity_units': 50 + h(seed, n, 'c-' + str(i)) % 500})
    pid = 'PKG-' + hashlib.sha256(f'{seed}-{n}-packet'.encode()).hexdigest()[:8].upper() + '-' + str(n)
    if t == 0:
        lines = ['SHIFT PLANNING PACKET ' + pid, 'Prepared for the line-loading meeting.', '', 'Worker performance log (observed units per shift):']
        for x in workers:
            lines.append('  ' + x['name'] + ' - ' + str(x['units_per_shift']) + ' units')
        lines += ['', 'Machine capacity schedule (maximum units per shift):']
        for x in machines:
            lines.append('  ' + x['name'] + ' - ' + str(x['capacity_units']) + ' units')
        lines += ['', 'Delay notice: ' + cue + ' reported for the next shift.']
    elif t == 1:
        lines = ['PRODUCTION ASSIGNMENT WORKSHEET ' + pid, 'Line-loading desk copy', '', 'Equipment limits first:']
        lines.append('Equipment | Max units/shift')
        for x in machines:
            lines.append(x['name'] + ' | ' + str(x['capacity_units']))
        lines += ['', 'Crew output (units completed per shift):']
        for x in workers:
            lines.append(x['name'] + ' | ' + str(x['units_per_shift']))
        lines += ['', 'Schedule risk: ' + cue + ' reported by the floor lead.']
    elif t == 2:
        lines = ['DAILY STAFFING AND CAPACITY BRIEF ' + pid, 'Anticipated disruption: ' + cue + ' reported.', '', 'Machine capacity table:']
        lines.append('Machine | Capacity units')
        for x in machines:
            lines.append(x['name'] + ' | ' + str(x['capacity_units']))
        lines += ['', 'Worker output observations:']
        for x in workers:
            lines.append(x['name'] + ' | ' + str(x['units_per_shift']) + ' units/shift')
    elif t == 3:
        lines = ['WORK ASSIGNMENT RECONCILIATION SHEET ' + pid, '', 'Register of observed worker output:']
        lines.append('Worker | Units/shift')
        for x in workers:
            lines.append(x['name'] + ' | ' + str(x['units_per_shift']))
        lines += ['', 'Capacity register:']
        lines.append('Machine | Capacity units')
        for x in machines:
            lines.append(x['name'] + ' | ' + str(x['capacity_units']))
        lines += ['', 'Planner note: ' + cue + ' on the schedule.']
    else:
        lines = ['LINE LOADING PLAN ' + pid, '', 'Capacity constraints:']
        for x in machines:
            lines.append(x['name'] + ' - ' + str(x['capacity_units']) + ' units per shift')
        lines += ['', 'Crew performance:']
        for x in workers:
            lines.append(x['name'] + ' - ' + str(x['units_per_shift']) + ' units per shift')
        lines += ['', 'Delay flag: ' + cue + ' reported.']
    input_text = '\n'.join(lines)
    facts = {'workers': workers, 'machines': machines, 'delay_status': delay}
    row_id = 'v-' + hashlib.sha256(f'{seed}-{n}-row'.encode()).hexdigest()[:12] + '-408-' + f'{n:02d}'
    return {'id': row_id, 'sample_no': SAMPLE_NO, 'input': input_text, 'facts': facts}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        print(json.dumps(make_row(args.seed, n), separators=(',', ':')))

if __name__ == '__main__':
    main()
