import argparse
import datetime
import hashlib
import json

SAMPLE_NO = 1309

EQUIPMENT_PREFIXES = [
    ('AHU', 'Rooftop Air Handler'),
    ('CHW', 'Chilled Water Pump'),
    ('EF', 'Exhaust Fan'),
    ('MCC', 'Motor Control Center'),
    ('UPS', 'Uninterruptible Power Supply'),
    ('VFD', 'Variable Frequency Drive'),
    ('BOI', 'Boiler Feed Unit'),
    ('CT', 'Cooling Tower Cell'),
    ('GEN', 'Standby Generator'),
    ('PMP', 'Circulation Pump')
]

TECHNICIANS = [
    'Mara Voss', 'Ilya Chen', 'Dana Whitlock', 'Owen Marsh',
    'Priya Nandakumar', 'Luis Arriaga', 'Tessa Lindqvist', 'Noah Bell',
    'Rina Okafor', 'Caleb Strand', 'Mina Haddad', 'Jonas Pike',
    'Elena Rusk', 'Theo Vance', 'Amara Cole', 'Felix Moreau',
    'Sana Iqbal', 'Victor Hale', 'Nora Finch', 'Emil Sorensen'
]

DOC_PREFIXES = ['WO', 'MR', 'SR', 'AR', 'SV', 'CL', 'WT', 'SO', 'FD', 'HC']

TEMPLATES = [
    '''OVERHAUL WORK ORDER PACKET
Work order: {doc}
Asset: {equipment}
Work performed: {wt_cue} of the unit.
Completion date: {work_date}
Assigned technician: {technician}
Document status: {so_cue}''',
    '''MAINTENANCE COMPLETION LOG
Log entry {doc}
Date completed {work_date}
Equipment tag {equipment}
Technician {technician}
Action taken: {wt_cue}
Sign-off: {so_cue}''',
    '''VENDOR SERVICE REPORT
Report no. {doc}
Customer asset: {equipment}
Service date: {work_date}
Performed by: {technician}
Service classification: {wt_cue}
Authorization: {so_cue}''',
    '''ASSET MAINTENANCE REGISTER
Row {doc}
Asset ID | {equipment}
Completed | {work_date}
Work order type | {wt_cue}
Technician | {technician}
Overhaul document | {so_cue}''',
    '''SERVICE INVOICE AND OVERHAUL RECORD
Invoice {doc}
Equipment: {equipment}
Service completion: {work_date}
Technician: {technician}
Line item: {wt_cue}
Signature block: {so_cue}''',
    '''OVERHAUL CLOSEOUT MEMO
Memo {doc}
Unit: {equipment}
Closed: {work_date}
Crew lead: {technician}
Disposition: {wt_cue}
Document control: {so_cue}''',
    '''WORK TICKET
Ticket {doc}
Asset {equipment}
Finished {work_date}
Mechanic {technician}
Ticket category: {wt_cue}
Ticket status: {so_cue}''',
    '''SERVICE ORDER SCHEDULE
Order {doc}
Equipment schedule cell: {equipment}
Completion cell: {work_date}
Technician cell: {technician}
Work type cell: {wt_cue}
Sign-off cell: {so_cue}''',
    '''FIELD SERVICE DOCKET
Docket {doc}
Machine: {equipment}
Date closed: {work_date}
Field tech: {technician}
Job class: {wt_cue}
Paperwork: {so_cue}''',
    '''EQUIPMENT HISTORY CARD
Card {doc}
Unit history: {equipment}
Last service: {work_date}
Service technician: {technician}
History code: {wt_cue}
Record status: {so_cue}'''
]

def make_row(seed, i):
    base = hashlib.sha256(f'{seed}-{i}'.encode()).hexdigest()
    prefix, desc = EQUIPMENT_PREFIXES[int(base[0:4], 16) % len(EQUIPMENT_PREFIXES)]
    num = 100 + int(base[4:8], 16) % 800 + i * 13
    equipment = f'{prefix}-{num} {desc}'
    technician = TECHNICIANS[int(base[8:12], 16) % len(TECHNICIANS)]
    year = 2021 + int(base[12:16], 16) % 5
    month = 1 + int(base[16:20], 16) % 12
    day = 1 + int(base[20:24], 16) % 28
    work_date = datetime.date(year, month, day).isoformat()
    work_type = 'replaced' if i % 2 == 0 else 'repaired'
    sign_off = 'signed' if i % 2 == 0 else 'unsigned'
    if work_type == 'replaced':
        wt_cues = ['replaced', 'replacement']
    else:
        wt_cues = ['repaired', 'repair']
    wt_cue = wt_cues[int(base[24:28], 16) % len(wt_cues)]
    if sign_off == 'signed':
        so_cues = ['signed off', 'signed by', 'signature']
    else:
        so_cues = ['unsigned', 'not signed', 'pending signature']
    so_cue = so_cues[int(base[28:32], 16) % len(so_cues)]
    doc = f'{DOC_PREFIXES[i % len(DOC_PREFIXES)]}-{1000 + int(base[32:36], 16) % 9000}'
    template = TEMPLATES[i % len(TEMPLATES)]
    input_text = template.format(doc=doc, equipment=equipment, work_date=work_date, technician=technician, wt_cue=wt_cue, so_cue=so_cue)
    facts = {
        'equipment': equipment,
        'work_type': work_type,
        'work_date': work_date,
        'technician': technician,
        'sign_off': sign_off
    }
    return {
        'id': f'v-t1309-{base[:10]}',
        'sample_no': SAMPLE_NO,
        'input': input_text,
        'facts': facts
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    for i in range(args.per_task):
        row = make_row(args.seed, i)
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
