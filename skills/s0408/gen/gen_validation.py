import argparse
import hashlib
import json

WORKERS = ['Dana Whitfield', 'Tomas Reyes', 'Mei Lin Ortiz', 'Harbor Quinn', 'Elena Voss', 'Marcus Bell', 'Priya Nandakumar', 'Jonas Reed', 'Amara Okafor', 'Felix Moreau', 'Nina Patel', 'Owen Clarke']
MACHINES = ['CNC Mill 2', 'Press 7', 'Lathe 3', 'Packaging Line A', 'Weld Cell 4', 'Drill Bank 1', 'Molding Press 9', 'Assembly Bench 6', 'Laser Cutter 2', 'Heat Treat Oven 5']
PREFIXES = ['WO', 'J', 'MO', 'ORD', 'JOB']

def digest_int(seed, i, tag):
    return int.from_bytes(hashlib.sha256((seed + '-' + str(i) + '-' + tag).encode()).digest()[:8], 'big')

def pick(seq, h):
    return seq[h % len(seq)]

def fmt_num(n):
    return format(n, ',d')

def t1(f, meta):
    lines = ['SHIFT ASSIGNMENT PACKET ' + meta, 'Supervisor overtime ceiling: ' + str(f['overtime_limit_min']) + ' minutes per job before reassignment.', 'Work Order | Assigned Worker | Station | Units | Rated Capacity | Performance | Anticipated Delay | Window']
    for j in f['jobs']:
        lines.append(' | '.join([j['job_id'], j['worker'], j['machine'], fmt_num(j['units']), fmt_num(j['rate_per_hr']) + ' units/hr', str(j['efficiency_pct']) + '%', str(j['delay_min']) + ' min', str(j['window_min']) + ' min']))
    return '\n'.join(lines)

def t2(f, meta):
    lines = ['PRODUCTION CONTROL BOARD ' + meta, 'Reassignment trigger: more than ' + str(f['overtime_limit_min']) + ' minutes of overtime on a job.']
    for j in f['jobs']:
        lines.append('Window ' + str(j['window_min']) + ' min; delay ' + str(j['delay_min']) + ' min; performance ' + str(j['efficiency_pct']) + ' percent; rated ' + fmt_num(j['rate_per_hr']) + ' per hour; units ' + fmt_num(j['units']) + '; station ' + j['machine'] + '; worker ' + j['worker'] + '; order ' + j['job_id'] + '.')
    return '\n'.join(lines)

def t3(f, meta):
    lines = ['DISPATCH REGISTER ' + meta, 'Overtime ceiling: ' + str(f['overtime_limit_min']) + ' min', 'job | window | delay | machine | worker | units | rate | efficiency']
    for j in f['jobs']:
        lines.append(' | '.join([j['job_id'], str(j['window_min']), str(j['delay_min']), j['machine'], j['worker'], fmt_num(j['units']), fmt_num(j['rate_per_hr']), str(j['efficiency_pct']) + '%']))
    return '\n'.join(lines)

def t4(f, meta):
    lines = ['CAPACITY PLANNING MEMO ' + meta, 'The supervisor will reassign any job whose overtime exceeds ' + str(f['overtime_limit_min']) + ' minutes.']
    for j in f['jobs']:
        lines.append('For ' + j['job_id'] + ', ' + j['worker'] + ' is assigned to ' + j['machine'] + '. The job calls for ' + fmt_num(j['units']) + ' units at a rated ' + fmt_num(j['rate_per_hr']) + ' units per hour. Performance is ' + str(j['efficiency_pct']) + ' percent, anticipated delay is ' + str(j['delay_min']) + ' minutes, and the scheduled window is ' + str(j['window_min']) + ' minutes.')
    return '\n'.join(lines)

def t5(f, meta):
    lines = ['WORK ORDER PACKET ' + meta, 'Policy: overtime above ' + str(f['overtime_limit_min']) + ' minutes requires reassignment.']
    for j in f['jobs']:
        lines.append('---')
        lines.append('Machine: ' + j['machine'])
        lines.append('Order: ' + j['job_id'])
        lines.append('Window: ' + str(j['window_min']) + ' min')
        lines.append('Worker: ' + j['worker'])
        lines.append('Delay: ' + str(j['delay_min']) + ' min')
        lines.append('Units: ' + fmt_num(j['units']))
        lines.append('Efficiency: ' + str(j['efficiency_pct']) + '%')
        lines.append('Rated capacity: ' + fmt_num(j['rate_per_hr']) + ' units/hr')
    return '\n'.join(lines)

def t6(f, meta):
    lines = ['SHIFT SHEET ' + meta, 'Overtime limit ' + str(f['overtime_limit_min']) + ' min.']
    lines.append('Station | Job | Worker | Window | Delay | Units | Efficiency | Capacity')
    for j in f['jobs']:
        lines.append(' | '.join([j['machine'], j['job_id'], j['worker'], str(j['window_min']), str(j['delay_min']), fmt_num(j['units']), str(j['efficiency_pct']) + '%', fmt_num(j['rate_per_hr'])]))
    return '\n'.join(lines)

def t7(f, meta):
    lines = ['MAINTENANCE AND PRODUCTION SCHEDULE ' + meta, 'Reassignment threshold: ' + str(f['overtime_limit_min']) + ' minutes overtime.']
    lines.append('Job ID | Window | Machine | Delay | Worker | Units | Rate | Efficiency')
    for j in f['jobs']:
        lines.append(' | '.join([j['job_id'], str(j['window_min']), j['machine'], str(j['delay_min']), j['worker'], fmt_num(j['units']), fmt_num(j['rate_per_hr']), str(j['efficiency_pct']) + ' percent']))
    return '\n'.join(lines)

def t8(f, meta):
    lines = ['SUPERVISOR ASSIGNMENT LOG ' + meta, 'Rule: ' + str(f['overtime_limit_min']) + ' minutes is the maximum overtime before a job moves.']
    for j in f['jobs']:
        lines.append(j['job_id'] + ' -- ' + j['worker'] + ' on ' + j['machine'] + '; ' + fmt_num(j['units']) + ' units; ' + fmt_num(j['rate_per_hr']) + ' units/hr; ' + str(j['efficiency_pct']) + ' percent; delay ' + str(j['delay_min']) + ' min; window ' + str(j['window_min']) + ' min.')
    return '\n'.join(lines)

def t9(f, meta):
    lines = ['ROUTING SLIP BUNDLE ' + meta, 'Overtime cap: ' + str(f['overtime_limit_min']) + ' min per job.']
    for j in f['jobs']:
        lines.append('Order ' + j['job_id'] + ' worker=' + j['worker'] + ' machine=' + j['machine'])
        lines.append('units=' + fmt_num(j['units']) + ' rate=' + fmt_num(j['rate_per_hr']) + ' efficiency=' + str(j['efficiency_pct']) + '%')
        lines.append('delay=' + str(j['delay_min']) + ' window=' + str(j['window_min']))
    return '\n'.join(lines)

def t10(f, meta):
    lines = ['DAILY PRODUCTION ROSTER ' + meta, 'Supervisor limit: ' + str(f['overtime_limit_min']) + ' minutes of overtime per job.']
    lines.append('Order | Worker | Machine | Units | Capacity | Performance | Delay | Window')
    for j in f['jobs']:
        lines.append(' | '.join([j['job_id'], j['worker'], j['machine'], fmt_num(j['units']), fmt_num(j['rate_per_hr']), str(j['efficiency_pct']) + '%', str(j['delay_min']) + ' min', str(j['window_min']) + ' min']))
    return '\n'.join(lines)

def t11(f, meta):
    lines = ['OPERATIONS HANDOFF ' + meta, 'Any job projected over ' + str(f['overtime_limit_min']) + ' minutes of overtime is to be reassigned.']
    for j in f['jobs']:
        lines.append(j['machine'] + ' / ' + j['job_id'] + ': ' + j['worker'] + ', ' + fmt_num(j['units']) + ' units, rated ' + fmt_num(j['rate_per_hr']) + ' per hour, ' + str(j['efficiency_pct']) + ' percent efficiency, ' + str(j['delay_min']) + ' minutes delay, ' + str(j['window_min']) + ' minutes window.')
    return '\n'.join(lines)

def t12(f, meta):
    lines = ['MACHINE LOADING SHEET ' + meta, 'Overtime ceiling ' + str(f['overtime_limit_min']) + ' min.']
    lines.append('Machine | Job | Worker | Window | Delay | Units | Rate | Efficiency')
    for j in f['jobs']:
        lines.append(' | '.join([j['machine'], j['job_id'], j['worker'], str(j['window_min']) + ' min', str(j['delay_min']) + ' min', fmt_num(j['units']), fmt_num(j['rate_per_hr']) + ' units/hr', str(j['efficiency_pct']) + ' percent']))
    return '\n'.join(lines)

TEMPLATES = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10, t11, t12]

def make_facts(seed, i):
    h0 = digest_int(seed, i, 'facts')
    ot = pick([30, 45, 60, 75, 90], h0)
    nj = 1 + (digest_int(seed, i, 'nj') % 4)
    jobs = []
    used = set()
    for j in range(nj):
        hj = digest_int(seed, i, 'job' + str(j))
        prefix = pick(PREFIXES, hj)
        num = 1000 + ((hj >> 8) % 8000)
        job_id = prefix + '-' + str(num)
        while job_id in used:
            num += 1
            job_id = prefix + '-' + str(num)
        used.add(job_id)
        worker = pick(WORKERS, (hj >> 3) % 1000)
        machine = pick(MACHINES, (hj >> 6) % 1000)
        units = 15 + (hj % 2500)
        rate = 4 + ((hj >> 5) % 600)
        eff = 55 + ((hj >> 10) % 46)
        delay = pick([0, 0, 10, 15, 30, 45, 60, 90, 120, 180], (hj >> 15) % 1000)
        window = 90 + ((hj >> 20) % 700)
        if j == 0 and i % 4 == 0:
            delay = ot + 15
        jobs.append({'job_id': job_id, 'worker': worker, 'machine': machine, 'units': units, 'rate_per_hr': rate, 'efficiency_pct': eff, 'delay_min': delay, 'window_min': window})
    return {'overtime_limit_min': ot, 'jobs': jobs}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    n = args.per_task
    base = digest_int(args.seed, 0, 'template')
    for i in range(n):
        facts = make_facts(args.seed, i)
        meta = 'REF-' + format(digest_int(args.seed, i, 'meta') % 100000, '05d')
        tidx = (base + i) % len(TEMPLATES)
        text = TEMPLATES[tidx](facts, meta)
        ident = 'v-' + hashlib.sha256((args.seed + '-id-' + str(i)).encode()).hexdigest()[:12] + '-' + format(i, '02d')
        row = {'id': ident, 'sample_no': 408, 'input': text, 'facts': facts}
        print(json.dumps(row, ensure_ascii=False, separators=(',', ':')))

if __name__ == '__main__':
    main()
