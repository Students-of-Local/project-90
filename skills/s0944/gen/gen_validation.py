import argparse
import hashlib
import json

FIRST = ['Maya','Liam','Ava','Noah','Zoe','Ethan','Ivy','Lucas','Nora','Owen','Priya','Quinn','Rosa','Sam','Tara','Umar','Vera','Wes','Xena','Yara','Zane','Aria','Ben','Cleo','Dara','Eli','Faye','Gus','Hana','Ira']
LAST = ['Chen','Patel','Nguyen','Garcia','Kim','Ali','Brown','Davis','Evans','Ford','Green','Hall','Ito','Jones','Khan','Lee','Moss','Nolan','Ortiz','Park','Reed','Singh','Turner','Vale','Wong','Young','Zimm','Ash','Bell','Cruz']

WING_VALS = ['north_wing','south_wing','east_wing']
WING_CUES = ['North Wing','South Wing','East Wing']
YEAR_VALS = ['first_year','sophomore','junior','senior']
YEAR_CUES = ['first-year','sophomore','junior','senior']
ADA_VALS = ['required','none']
ADA_CUES = ['ADA: required','ADA: none']
TYPE_VALS = ['accessible','standard']
TYPE_CUES = ['ADA accessible','standard']
STATUS_VALS = ['available','out_of_service']
STATUS_CUES = ['available','out of service']

def h(seed, i, salt):
    return int.from_bytes(hashlib.sha256((seed + '-' + str(i) + '-' + salt).encode()).digest()[:8], 'big')

def pick(seed, i, salt, seq):
    return seq[h(seed, i, salt) % len(seq)]

def make_case(seed, i):
    ns = 3 + h(seed, i, 'ns') % 10
    nr = 3 + h(seed, i, 'nr') % 8
    app_base = 1000 + h(seed, i, 'app') % 7000
    room_base = 100 + h(seed, i, 'room') % 800
    students = []
    for j in range(ns):
        name = pick(seed, i, 'fn' + str(j), FIRST) + ' ' + pick(seed, i, 'ln' + str(j), LAST)
        wi = (h(seed, i, 'w' + str(j)) + j + i) % 3
        yi = (h(seed, i, 'y' + str(j)) + j) % 4
        ai = (h(seed, i, 'a' + str(j)) + j) % 2
        app_no = app_base + j * 13
        students.append({'name': name, 'eligible_wing': WING_VALS[wi], 'class_year': YEAR_VALS[yi], 'app_no': app_no, 'accessibility_need': ADA_VALS[ai], 'wc': WING_CUES[wi], 'yc': YEAR_CUES[yi], 'ac': ADA_CUES[ai]})
    rooms = []
    for j in range(nr):
        wi = (h(seed, i, 'rw' + str(j)) + j + i + 1) % 3
        beds = 1 + h(seed, i, 'b' + str(j)) % 4
        held = h(seed, i, 'h' + str(j)) % (beds + 1)
        ti = (h(seed, i, 't' + str(j)) + j) % 2
        si = (h(seed, i, 's' + str(j)) + j) % 2
        number = room_base + j * 17
        rooms.append({'number': number, 'wing': WING_VALS[wi], 'beds': beds, 'held_beds': held, 'room_type': TYPE_VALS[ti], 'status': STATUS_VALS[si], 'wc': WING_CUES[wi], 'tc': TYPE_CUES[ti], 'sc': STATUS_CUES[si]})
    return students, rooms

def render0(students, rooms, docid):
    lines = ['HOUSING PACKET ' + docid, '', 'APPLICANT ROSTER', 'App No | Applicant | Class Year | Eligible Wing | ADA Need']
    for s in students:
        lines.append('{} | {} | {} | {} | {}'.format(s['app_no'], s['name'], s['yc'], s['wc'], s['ac']))
    lines += ['', 'ROOM INVENTORY', 'Room | Wing | Beds | Held Beds | Room Type | Status']
    for r in rooms:
        lines.append('{} | {} | {} | {} | {} | {}'.format(r['number'], r['wc'], r['beds'], r['held_beds'], r['tc'], r['sc']))
    return '\n'.join(lines)

def render1(students, rooms, docid):
    lines = ['MEMORANDUM', 'To: Residential Life', 'Re: ' + docid, '', 'Applicants:']
    for s in students:
        lines.append('App {}: {}; {}; {}; {}.'.format(s['app_no'], s['name'], s['yc'], s['wc'], s['ac']))
    lines += ['', 'Rooms:']
    for r in rooms:
        lines.append('Room {}: {}; {} beds, {} held; {}; {}.'.format(r['number'], r['wc'], r['beds'], r['held_beds'], r['tc'], r['sc']))
    return '\n'.join(lines)

def render2(students, rooms, docid):
    lines = ['APPLICATION REVIEW ' + docid]
    for s in students:
        lines += ['Name: ' + s['name'], 'ADA: ' + s['ac'], 'App No: ' + str(s['app_no']), 'Wing: ' + s['wc'], 'Class: ' + s['yc'], '---']
    lines += ['ROOM FORM']
    for r in rooms:
        lines += ['Status: ' + r['sc'], 'Type: ' + r['tc'], 'Held: ' + str(r['held_beds']), 'Beds: ' + str(r['beds']), 'Wing: ' + r['wc'], 'Room: ' + str(r['number']), '---']
    return '\n'.join(lines)

def render3(students, rooms, docid):
    lines = ['TERM HOUSING SCHEDULE ' + docid, 'Applicants (Class | App | Name | Wing | ADA):']
    for s in students:
        lines.append('{} | {} | {} | {} | {}'.format(s['yc'], s['app_no'], s['name'], s['wc'], s['ac']))
    lines += ['', 'Rooms (Status | Type | Held | Beds | Wing | Room):']
    for r in rooms:
        lines.append('{} | {} | {} | {} | {} | {}'.format(r['sc'], r['tc'], r['held_beds'], r['beds'], r['wc'], r['number']))
    return '\n'.join(lines)

def render4(students, rooms, docid):
    parts = ['PACKET ' + docid + '. The applicant roster reads as follows. ']
    for s in students:
        parts.append('Applicant {}, {}, is a {} eligible for the {} with {}. '.format(s['app_no'], s['name'], s['yc'], s['wc'], s['ac']))
    parts.append('The room inventory is: ')
    for r in rooms:
        parts.append('Room {} in the {} has {} beds, {} already held, is {}, and is {}. '.format(r['number'], r['wc'], r['beds'], r['held_beds'], r['tc'], r['sc']))
    return ''.join(parts)

def render5(students, rooms, docid):
    lines = ['packet_id,app_no,name,class_year,eligible_wing,accessibility_need']
    for s in students:
        lines.append('{}, {}, {}, {}, {}, {}'.format(docid, s['app_no'], s['name'], s['yc'], s['wc'], s['ac']))
    lines += ['', 'room_no,wing,beds,held_beds,room_type,status']
    for r in rooms:
        lines.append('{}, {}, {}, {}, {}, {}'.format(r['number'], r['wc'], r['beds'], r['held_beds'], r['tc'], r['sc']))
    return '\n'.join(lines)

def render6(students, rooms, docid):
    lines = ['ROSTER / ROOMS ' + docid]
    for s in students:
        lines.append('APP {} :: {} :: {} :: {} :: {}'.format(s['app_no'], s['name'], s['yc'], s['wc'], s['ac']))
    lines += ['', 'ROOM LIST']
    for r in rooms:
        lines.append('ROOM {} :: {} :: {} beds :: {} held :: {} :: {}'.format(r['number'], r['wc'], r['beds'], r['held_beds'], r['tc'], r['sc']))
    return '\n'.join(lines)

def render7(students, rooms, docid):
    lines = ['CLASS ROSTER ' + docid, 'Class | Name | App | Wing | ADA']
    for s in students:
        lines.append('{} | {} | {} | {} | {}'.format(s['yc'], s['name'], s['app_no'], s['wc'], s['ac']))
    lines += ['', 'ROOM LIST', 'Room | Type | Status | Wing | Beds | Held']
    for r in rooms:
        lines.append('{} | {} | {} | {} | {} | {}'.format(r['number'], r['tc'], r['sc'], r['wc'], r['beds'], r['held_beds']))
    return '\n'.join(lines)

def render8(students, rooms, docid):
    lines = ['ROOMING COMMITTEE PACKET ' + docid, 'Rooms:']
    for r in rooms:
        lines.append('Room {}: {}; {} beds, {} held; {}; {}.'.format(r['number'], r['wc'], r['beds'], r['held_beds'], r['tc'], r['sc']))
    lines += ['', 'Applicants:']
    for s in students:
        lines.append('App {}: {}; {}; {}; {}.'.format(s['app_no'], s['name'], s['yc'], s['wc'], s['ac']))
    return '\n'.join(lines)

def render9(students, rooms, docid):
    lines = ['FORM H-204 ' + docid, 'Section A - Applicants']
    for s in students:
        lines.append('A{} {} / {} / {} / {}'.format(s['app_no'], s['name'], s['wc'], s['yc'], s['ac']))
    lines += ['', 'Section B - Rooms']
    for r in rooms:
        lines.append('B{} {} / {}/{} / {} / {}'.format(r['number'], r['wc'], r['beds'], r['held_beds'], r['tc'], r['sc']))
    return '\n'.join(lines)

RENDERS = [render0, render1, render2, render3, render4, render5, render6, render7, render8, render9]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    for i in range(args.per_task):
        students, rooms = make_case(args.seed, i)
        docid = 'PKT-{:02d}-{:05d}'.format(i + 1, h(args.seed, i, 'doc') % 100000)
        text = RENDERS[i % len(RENDERS)](students, rooms, docid)
        facts_students = []
        for s in students:
            facts_students.append({'name': s['name'], 'eligible_wing': s['eligible_wing'], 'class_year': s['class_year'], 'app_no': s['app_no'], 'accessibility_need': s['accessibility_need']})
        facts_rooms = []
        for r in rooms:
            facts_rooms.append({'number': r['number'], 'wing': r['wing'], 'beds': r['beds'], 'held_beds': r['held_beds'], 'room_type': r['room_type'], 'status': r['status']})
        row = {'id': 'v-{:02d}{:010d}'.format(i, h(args.seed, i, 'id') % 10000000000), 'sample_no': 944, 'input': text, 'facts': {'students': facts_students, 'rooms': facts_rooms}}
        print(json.dumps(row, ensure_ascii=False))

if __name__ == '__main__':
    main()
