import argparse
import hashlib
import json

CUES = {
    'test': ['test report', 'test'],
    'maintenance': ['maintenance report', 'maintenance'],
    'pass': ['passed', 'pass'],
    'fail': ['failed', 'fail'],
}
A = ['Harbor', 'Birchwood', 'Summit', 'Lakeview', 'Cedar Point', 'Northgate', 'Redfern', 'Alder', 'Kestrel', 'Millbrook', 'Oakhurst', 'Violet Bay']
B = ['Supply', 'Hotel Group', 'Learning Center', 'Cinemas', 'Event Hall', 'Medical Plaza', 'Studios', 'Church', 'Logistics', 'Arena']
C = ['Co', 'LLC', 'Inc', 'Ltd', 'Corp', 'Partners', 'Group']
EQ = ['ceiling projector', 'wall display array', 'conference DSP rack', 'PA amplifier', 'video wall controller', 'wireless mic system', 'lecture capture camera', 'matrix switcher']
TECH = ['Dana Ruiz', 'Omar Haddad', 'Priya Nair', 'Lee Whitcomb', 'Tomas Berg', 'Alicia Moon', 'Sam Okafor', 'Jin Park']
SITE = ['Room 4B', 'Main Hall', 'Studio C', 'Level 2 lobby', 'Boardroom', 'Annex 7', 'Gym stage', 'Suite 310']
PARTS = ['HDMI cable', 'lamp module', 'power supply', 'rack screw kit', 'mic capsule', 'fan unit']
INT = [7, 14, 28, 30, 45, 60, 90, 120, 180, 365, 730, 1095, 1460, 1825]


def H(s, n, k):
    return int(hashlib.sha256(f'{s}-{n}-{k}'.encode()).hexdigest()[:12], 16)


def pick(s, n, k, lst):
    return lst[H(s, n, k) % len(lst)]


def fmt(v, s, n):
    if v >= 1000 and H(s, n, 'c') % 2 == 0:
        return f'{v:,}'
    return str(v)


def gen(s, n):
    rt = ['test', 'maintenance'][n % 2]
    res = ['pass', 'fail'][(n // 2) % 2]
    rtp = pick(s, n, 'rtp', CUES[rt])
    resp = pick(s, n, 'resp', CUES[res])
    num = 1000 + H(s, n, 'wo') % 9000
    pre = pick(s, n, 'pre', ['WO-', 'WO-', 'AV-WO-', 'WO'])
    wo = f'{pre}{num}'
    client = f'{pick(s, n, 'a', A)} {pick(s, n, 'b', B)} {pick(s, n, 'c', C)}'
    days = pick(s, n, 'd', INT)
    ds = fmt(days, s, n)
    tech = pick(s, n, 't', TECH)
    site = pick(s, n, 'site', SITE)
    eq = pick(s, n, 'eq', EQ)
    part = pick(s, n, 'part', PARTS)
    qty = 1 + H(s, n, 'q') % 6
    hrs = 1 + H(s, n, 'h') % 9
    db = 60 + H(s, n, 'db') % 30
    date = f'2024-{1 + H(s, n, 'm') % 12:02d}-{1 + H(s, n, 'dd') % 28:02d}'
    ab = H(s, n, 'ab') % 2 == 0
    lay = (n + s) % 3
    if lay == 0:
        idl = pick(s, n, 'l1', ['WO #', 'Work order', 'Ticket ref', 'WO'])
        cl = pick(s, n, 'l2', ['Client', 'Customer', 'Account'])
        tl = pick(s, n, 'l3', ['Record type', 'Type', 'Paperwork'])
        ol = pick(s, n, 'l4', ['Outcome', 'Result', 'Status'])
        il = pick(s, n, 'l5', ['Interval (days)', 'Next service in (days)', 'Service cycle (days)'])
        cols = [(idl, wo), (cl, client), (tl, rtp), (ol, resp), (il, ds),
                ('Site', site), ('Equipment', eq), ('Tech', tech), ('Date', date),
                ('Hrs' if ab else 'Hours on site', str(hrs)),
                ('Qty' if ab else 'Quantity', f'{qty} x {part}')]
        k = H(s, n, 'sh') % len(cols)
        cols = cols[k:] + cols[:k]
        if H(s, n, 'sh2') % 2:
            cols.reverse()
        head = ' | '.join(c[0] for c in cols)
        row = ' | '.join(c[1] for c in cols)
        return f'Field service register extract, {tech}\'s route\n{head}\n{row}\nReadings logged: audio level {db} dB at the listening position.'
    if lay == 1:
        if H(s, n, 'v') % 2:
            s1 = f'{client} called us out to {site}, and {tech} handled {eq} on {date} under {wo}.'
        else:
            s1 = f'On {date}, {tech} went to {site} for {client} to work on the {eq}, logged as {wo}.'
        s2 = pick(s, n, 's2', [f'Filed under {rtp}.', f'The paperwork type is {rtp}.'])
        s3 = pick(s, n, 's3', [f'Outcome recorded as {resp}.', f'The unit {resp} at the end of the visit.' if resp.endswith('ed') else f'Final outcome: {resp}.'])
        s4 = pick(s, n, 's4', [f'The customer wants the next visit every {ds} days.', f'Service interval on this contract is {ds} days.'])
        s5 = f'Used {qty} {part} and {hrs} {'hrs' if ab else 'hours'} on site; audio level read {db} dB.'
        return ' '.join([s1, s2, s3, s5, s4])
    d1 = f'Dispatch ticket\nOrder {wo} for {client}\nSite: {site}; unit: {eq}\nScheduled {date}, assigned to {tech}'
    d2 = f'Bench sheet\nPaperwork: {rtp}\nParts: {qty} {part}\nTime: {hrs} {'hrs' if ab else 'hours'}; level {db} dB'
    d3 = f'Closeout memo\nOutcome: {resp}\nCustomer cycle: every {ds} days'
    return '\n---\n'.join([d1, d2, d3])


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', type=int, default=0)
    p.add_argument('--per-task', type=int, default=10)
    a = p.parse_args()
    s = a.seed
    for n in range(a.per_task):
        rt = ['test', 'maintenance'][n % 2]
        res = ['pass', 'fail'][(n // 2) % 2]
        text = gen(s, n)
        # recover facts from the same deterministic choices
        num = 1000 + H(s, n, 'wo') % 9000
        pre = pick(s, n, 'pre', ['WO-', 'WO-', 'AV-WO-', 'WO'])
        client = f'{pick(s, n, 'a', A)} {pick(s, n, 'b', B)} {pick(s, n, 'c', C)}'
        facts = {
            'work_order_id': f'{pre}{num}',
            'client': client,
            'report_type': rt,
            'result': res,
            'interval_days': pick(s, n, 'd', INT),
        }
        print(json.dumps({'id': f'd-s{s}-t1335-{n:02d}', 'sample_no': 1335, 'input': text, 'facts': facts}))


main()
