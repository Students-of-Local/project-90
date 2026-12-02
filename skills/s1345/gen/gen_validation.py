import argparse
import hashlib
import json
import string

SAMPLE_NO = 1345
VALUES = ['on_track', 'at_risk', 'delayed', 'complete']
CUES = {
    'on_track': ['on track', 'on schedule'],
    'at_risk': ['at risk', 'slipping'],
    'delayed': ['delayed', 'behind schedule'],
    'complete': ['complete', 'closed out']
}
SITES = [
    'North Ridge Substation',
    'Cedar Hollow Tower Site',
    'Lakeview Microwave Hub',
    'Pine Creek Relay Station',
    'Maple Flats Equipment Yard',
    'Harbor Point Cell Site',
    'Granite Pass Tower',
    'Willow Bend Depot',
    'Red Mesa Radio Site',
    'Oak Terrace Switchgear'
]
TEMPLATES = [
'''PROJECT STATUS REPORT
Project {project_id} - {site}
Reporting period: week 14
Milestones completed: {completed} of {total}
Percent complete: {percent}%
Schedule status: {schedule_phrase}
Work details: tower sector 3 antenna alignment and coax weatherproofing; next: carrier acceptance test.''',
'''Site progress log for {site}
Project reference {project_id}
Completed milestones {completed}/{total}
Overall completion {percent} percent
Status note: {schedule_phrase}
Other work: grounding grid inspection, ice bridge torque check.''',
'''Project controls export
record: {project_id}
location: {site}
schedule state: {schedule_phrase}
percent complete field: {percent}%
milestone count done: {completed}
milestone count planned: {total}
work package: tower mount and radio unit swap.''',
'''Weekly field report
Site: {site}
Job: {project_id}
Plan milestones: {total}
Done milestones: {completed}
Progress: {percent} percent
Schedule: {schedule_phrase}
Details: splice loss readings, sector azimuth, backup power test.''',
'''Punch list and status summary
{site} / {project_id}
Schedule condition: {schedule_phrase}
Milestones closed: {completed} of {total}
Completion: {percent}%
Open work details: replace failed surge arrestor, label fiber runs, update as-built.''',
'''Commissioning log
Project {project_id}
Facility {site}
State: {schedule_phrase}
Percent complete {percent} percent
Milestones finished {completed}
Milestones in plan {total}
Notes: RF sweep, GPS timing, tower light check.''',
'''Progress dashboard extract
Project ID {project_id}
Site name {site}
Done {completed} / {total} milestones
Percent {percent}%
Schedule flag {schedule_phrase}
Other details: cable tray torque, antenna downtilt, site access.''',
'''Closeout packet cover sheet
Project: {project_id}
Site: {site}
Schedule: {schedule_phrase}
Milestones completed {completed} of {total}
Percent complete: {percent} percent
Work details: final inspection, spare parts inventory, training signoff.''',
'''Tower work order status
WO project {project_id}
Location {site}
Status line: {schedule_phrase}
Milestones done {completed}
Milestones total {total}
Percent complete {percent}%
Task notes: climb plan, rigging inspection, radio alignment.''',
'''Monthly project report
{site}
Project code {project_id}
Schedule assessment: {schedule_phrase}
Completion percentage: {percent} percent
Milestones achieved: {completed}
Milestones planned: {total}
Additional work details: structural bolt check, waveguide dryer, site housekeeping.'''
]

def digest(seed, n):
    return hashlib.sha256((seed + '-' + str(n)).encode()).digest()

def letters(x, length):
    out = []
    for _ in range(length):
        out.append(string.ascii_uppercase[x % 26])
        x //= 26
    return ''.join(out)

def make_row(seed, n):
    d = digest(seed, n)
    total = 4 + int.from_bytes(d[5:7], 'big') % 20
    completed = int.from_bytes(d[3:5], 'big') % (total + 1)
    percent = int.from_bytes(d[7:9], 'big') % 101
    enum = VALUES[(n + d[1]) % len(VALUES)]
    cues = CUES[enum]
    phrase = cues[d[2] % len(cues)]
    project_id = 'PRJ-' + letters(n + 1, 4) + letters(d[10] + d[11] * 256, 4)
    site = SITES[d[9] % len(SITES)]
    template = TEMPLATES[d[10] % len(TEMPLATES)]
    input_text = template.format(project_id=project_id, site=site, completed=completed, total=total, percent=percent, schedule_phrase=phrase)
    facts = {
        'project_id': project_id,
        'site': site,
        'milestones_completed': completed,
        'milestones_total': total,
        'percent_complete': percent,
        'schedule_state': enum
    }
    return {
        'id': 'v-' + str(SAMPLE_NO) + '-' + format(n, '02d'),
        'sample_no': SAMPLE_NO,
        'input': input_text,
        'facts': facts
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, default=10)
    args = parser.parse_args()
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
