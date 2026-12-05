import argparse
import hashlib
import json

OFFICERS = ['Dana Whitfield', 'Marcus Odell', 'Priya Raman', 'Eli Navarro', 'Sofia Grant', 'Jonah Pike', 'Mina Castell', 'Owen Hart', 'Lena Marsh', 'Caleb Ross', 'Nina Vale', 'Theo Brandt']
SITES = ['Harbor Supply Co', 'Pinecrest Medical Plaza', 'Northgate Logistics', 'Cedar Ridge Apartments', 'Union Cold Storage', 'Beacon Office Park', 'Riverside Market', 'Kestrel Data Center', 'Maple Court Residences', 'Ironline Fabrication', 'Summit Retail Annex', 'Willow Creek Depot']
DATES = ['2025-03-14', '14 Mar 2025', '2025-04-02', '02 Apr 2025', '2025-05-19', '19 May 2025', '2025-06-07', '07 Jun 2025']
LOCATIONS = ['Loading Dock 4', 'North Lot', 'Gate B', 'Warehouse 2', 'Lobby', 'Parking Deck level 2', 'Pharmacy corridor', 'East Stairwell', 'Service Yard', 'Main Entrance', 'Roof Access', 'Loading Bay 1', 'West Fence Line', 'Server Room', 'Break Room', 'Delivery Door', 'South Lot', 'Mezzanine', 'Utility Corridor', 'Guard House']
CUES = {
    'patrol': ['rounds completed', 'perimeter walk'],
    'visitor_sign_in': ['visitor signed in', 'contractor badge issued', 'delivery logged'],
    'equipment_check': ['cameras checked, working', 'radio tested', 'alarm panel tested, normal'],
    'equipment_damage': ['gate arm snapped', 'camera lens smashed', 'light fixture broken', 'alarm panel damaged'],
    'property_damage': ['window broken', 'fence cut', 'graffiti on wall', 'door frame damaged'],
    'theft': ['stolen', 'went missing', 'taken without permission'],
    'unauthorized_person': ['trespasser', 'found inside after hours', 'no badge'],
    'unusual_occurrence': ['suspicious vehicle', 'unexplained noise', 'water leak', 'alarm with no cause found']
}
ROW_EVENTS = [
    ['patrol', 'visitor_sign_in', 'equipment_check', 'equipment_damage'],
    ['property_damage', 'theft', 'unauthorized_person', 'unusual_occurrence'],
    ['patrol', 'theft', 'equipment_check', 'property_damage'],
    ['visitor_sign_in', 'unauthorized_person', 'unusual_occurrence', 'equipment_damage'],
    ['equipment_check', 'patrol', 'property_damage', 'theft'],
    ['unusual_occurrence', 'visitor_sign_in', 'equipment_damage', 'unauthorized_person'],
    ['theft', 'patrol', 'unusual_occurrence', 'equipment_check'],
    ['property_damage', 'equipment_damage', 'visitor_sign_in', 'patrol'],
    ['unauthorized_person', 'equipment_check', 'theft', 'unusual_occurrence'],
    ['patrol', 'property_damage', 'unauthorized_person', 'equipment_damage']
]
NL = chr(10)

def H(seed, n, salt):
    return int(hashlib.sha256((seed + '-' + str(n) + '-' + salt).encode()).hexdigest(), 16)

def pick(seed, n, salt, pool):
    return pool[H(seed, n, salt) % len(pool)]

def fmt_time(mins, style):
    h = (mins // 60) % 24
    m = mins % 60
    if style == 'colon':
        return f'{h:02d}:{m:02d}'
    return f'{h:02d}{m:02d}'

def make_row(seed, n, idx):
    off = H(seed, 0, 'off') % 10
    tidx = (idx + off) % 10
    officer = pick(seed, n, 'off', OFFICERS)
    site = pick(seed, n, 'site', SITES)
    date = pick(seed, n, 'date', DATES)
    style = 'colon' if idx % 2 == 0 else 'compact'
    start = H(seed, n, 'start') % 1440
    events = ROW_EVENTS[idx % len(ROW_EVENTS)]
    entries = []
    notes = []
    for j, et in enumerate(events):
        mins = (start + j * 47 + H(seed, n, 't' + str(j)) % 13) % 1440
        time_s = fmt_time(mins, style)
        loc = pick(seed, n, 'loc' + str(j), LOCATIONS)
        cue = pick(seed, n, 'cue' + et, CUES[et])
        entries.append({'time': time_s, 'location': loc, 'event_type': et})
        notes.append(cue)
    facts = {'officer': officer, 'site': site, 'shift_date': date, 'entries': entries}
    return facts, notes, tidx

def render(f, notes, t):
    L = []
    if t == 0:
        L.append('NORTHGATE SECURITY SERVICES')
        L.append('DAILY ACTIVITY REPORT')
        L.append('')
        L.append('Site: ' + f['site'])
        L.append('Reporting officer: ' + f['officer'])
        L.append('Shift date: ' + f['shift_date'])
        L.append('')
        L.append('Time    Location                 Note')
        L.append('----    --------                 ----')
        for e, note in zip(f['entries'], notes):
            L.append(e['time'].ljust(7) + ' ' + e['location'].ljust(24) + ' ' + note)
    elif t == 1:
        L.append('POST LOG / ' + f['shift_date'])
        L.append('Client: ' + f['site'])
        L.append('Officer: ' + f['officer'])
        L.append('')
        L.append('| Note | Time | Location |')
        L.append('|---|---|---|')
        for e, note in zip(f['entries'], notes):
            L.append('| ' + note + ' | ' + e['time'] + ' | ' + e['location'] + ' |')
    elif t == 2:
        L.append('SECURITY SHIFT RECORD')
        L.append('Date: ' + f['shift_date'])
        L.append('Officer: ' + f['officer'])
        L.append('Site: ' + f['site'])
        L.append('')
        for e, note in zip(f['entries'], notes):
            L.append('At ' + e['time'] + ', at ' + e['location'] + ', ' + note + '.')
    elif t == 3:
        L.append('DAILY GUARD LOG')
        L.append('Site: ' + f['site'])
        L.append('Date: ' + f['shift_date'])
        L.append('Officer: ' + f['officer'])
        L.append('')
        L.append('Location | Time | Note')
        L.append('--- | --- | ---')
        for e, note in zip(f['entries'], notes):
            L.append(e['location'] + ' | ' + e['time'] + ' | ' + note)
    elif t == 4:
        L.append('SHIFT RECORD')
        L.append('Officer: ' + f['officer'])
        L.append('Site: ' + f['site'])
        L.append('Date: ' + f['shift_date'])
        L.append('')
        for e, note in zip(f['entries'], notes):
            L.append(e['time'] + '  ' + e['location'] + '  ' + note)
    elif t == 5:
        L.append('DAILY SECURITY LOG')
        L.append('Site: ' + f['site'])
        L.append('Date: ' + f['shift_date'])
        L.append('Officer: ' + f['officer'])
        L.append('')
        for e, note in zip(f['entries'], notes):
            L.append('- ' + e['time'] + ' ' + e['location'] + ': ' + note)
    elif t == 6:
        L.append('POST ACTIVITY SHEET')
        L.append('Client: ' + f['site'])
        L.append('Shift: ' + f['shift_date'])
        L.append('Guard: ' + f['officer'])
        L.append('')
        L.append('time | location | note')
        for e, note in zip(f['entries'], notes):
            L.append(e['time'] + ' | ' + e['location'] + ' | ' + note)
    elif t == 7:
        L.append('GUARD HOUSE RECORD')
        L.append('Date: ' + f['shift_date'])
        L.append('Site: ' + f['site'])
        L.append('Officer: ' + f['officer'])
        L.append('')
        for e, note in zip(f['entries'], notes):
            L.append(e['time'] + ' - ' + e['location'] + ' - ' + note)
    elif t == 8:
        L.append('SECURITY DAILY LOG')
        L.append('Site: ' + f['site'])
        L.append('Officer: ' + f['officer'])
        L.append('Shift date: ' + f['shift_date'])
        L.append('')
        L.append('LOCATION | TIME | NOTE')
        for e, note in zip(f['entries'], notes):
            L.append(e['location'] + ' | ' + e['time'] + ' | ' + note)
    else:
        L.append('POST INCIDENT / ACTIVITY SHEET')
        L.append('Site: ' + f['site'])
        L.append('Date: ' + f['shift_date'])
        L.append('Reporting officer: ' + f['officer'])
        L.append('')
        for e, note in zip(f['entries'], notes):
            L.append('[' + e['time'] + '] ' + e['location'] + ' -- ' + note)
    return NL.join(L)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    for n in range(args.per_task):
        facts, notes, tidx = make_row(args.seed, n, n)
        text = render(facts, notes, tidx)
        row = {'id': 'v-881-' + f'{n:02d}', 'sample_no': 881, 'input': text, 'facts': facts}
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
