import argparse
import hashlib
import json

SAMPLE_NO = 1134

PROJECTS = [
    'Northline Fabrication',
    'Cedar & Pine Interiors',
    'Harborview Signage',
    'Mosaic Tile Studio',
    'Brightpath Print Shop',
    'Orchard Lane Millwork',
    'Summit Ridge Exhibits',
    'Bluewater Packaging',
    'Foundry Row Graphics',
    'Maple Court Renovations'
]

INSTRUCTIONS = [
    'Align the proof with the approved grid',
    'Correct the footer spacing on page two',
    'Revise the color callout for the cover panel',
    'Change the logo lockup to the revised mark',
    'Update the bleed marks on the outer trim',
    'Needs a second pass on the headline kerning',
    'Adjust the image crop to match the dieline',
    'Replace the placeholder swatch with the final ink',
    'Move the caption block below the rule',
    'Check the reverse type for legibility',
    'Modify the tab order on the insert sheet',
    'Approve the current layout for release',
    'No change to the approved cover proof',
    'Keep the panel copy as is',
    'Confirm the existing margin guides',
    'Leave the back cover unchanged'
]

ITEM_IDS = [
    'FB-101', 'FB-102', 'FB-103', 'FB-104',
    'FB-105', 'FB-106', 'FB-107', 'FB-108',
    'FB-109', 'FB-110', 'FB-111', 'FB-112',
    'FB-113', 'FB-114', 'FB-115', 'FB-116'
]

REV_YES = ['modify', 'revise', 'change', 'correct', 'needs']
REV_NO = ['approved', 'no change', 'as is']
STATUS_OPEN = ['pending', 'open', 'in progress']
STATUS_DONE = ['applied', 'completed', 'done']

def digest(seed, i, j=None):
    if j is None:
        raw = seed + '-' + str(i)
    else:
        raw = seed + '-' + str(i) + '-' + str(j)
    return hashlib.sha256(raw.encode()).digest()

def pick(seq, d, off):
    return seq[d[off % len(d)] % len(seq)]

def make_entries(seed, i):
    d0 = digest(seed, i)
    project = PROJECTS[d0[0] % len(PROJECTS)]
    count = 2 + (d0[1] % 3)
    entries = []
    used_ids = set()
    used_instr = set()
    for j in range(count):
        d = digest(seed, i, j)
        k = d[2] % len(ITEM_IDS)
        item_id = ITEM_IDS[k]
        while item_id in used_ids:
            k = (k + 1) % len(ITEM_IDS)
            item_id = ITEM_IDS[k]
        used_ids.add(item_id)
        q = d[3] % len(INSTRUCTIONS)
        instruction = INSTRUCTIONS[q]
        while instruction in used_instr:
            q = (q + 1) % len(INSTRUCTIONS)
            instruction = INSTRUCTIONS[q]
        used_instr.add(instruction)
        rev = 'yes' if (i + j) % 2 == 0 else 'no'
        status = 'done' if (i + j) % 3 == 0 else 'open'
        rev_cue = pick(REV_YES if rev == 'yes' else REV_NO, d, 4)
        status_cue = pick(STATUS_DONE if status == 'done' else STATUS_OPEN, d, 5)
        entries.append({
            'item_id': item_id,
            'instruction': instruction,
            'revision_needed': rev,
            'status': status,
            'rev_cue': rev_cue,
            'status_cue': status_cue,
            'station': 'Monitor ' + str(1 + (d[6] % 4))
        })
    return project, entries

def render(i, project, entries):
    nl = chr(10)
    if i % 10 == 0:
        lines = ['PRODUCTION CONTROL MONITOR WALL', 'Project: ' + project, 'Station 4 / WIP review', 'Entry | Screen | Feedback / instruction | Revision | Status']
        for e in entries:
            lines.append(' | '.join([e['item_id'], e['station'], e['instruction'], e['rev_cue'], e['status_cue']]))
        return nl.join(lines)
    if i % 10 == 1:
        lines = ['WIP feedback register - ' + project, 'item_id,station,instruction,revision,status']
        for e in entries:
            lines.append(','.join([e['item_id'], e['station'], e['instruction'], e['rev_cue'], e['status_cue']]))
        return nl.join(lines)
    if i % 10 == 2:
        lines = ['Monitor review notes', 'Project: ' + project, 'Review session: visual WIP check']
        for e in entries:
            lines.append('- ' + e['item_id'] + ' [' + e['station'] + '] ' + e['instruction'] + ' - revision: ' + e['rev_cue'] + '; status: ' + e['status_cue'])
        return nl.join(lines)
    if i % 10 == 3:
        lines = ['Project ' + project, 'Feedback schedule', 'ID / Instruction / Revision / Status']
        for e in entries:
            lines.append(' / '.join([e['item_id'], e['instruction'], e['rev_cue'], e['status_cue']]))
        return nl.join(lines)
    if i % 10 == 4:
        lines = ['Monitor transcript', 'Project: ' + project, 'Operator: production desk']
        for e in entries:
            lines.append(e['item_id'] + ': ' + e['instruction'] + ' | ' + e['rev_cue'] + ' | ' + e['status_cue'])
        return nl.join(lines)
    if i % 10 == 5:
        lines = ['Project: ' + project, 'Status | Revision | Instruction | Item | Station']
        for e in entries:
            lines.append(' | '.join([e['status_cue'], e['rev_cue'], e['instruction'], e['item_id'], e['station']]))
        return nl.join(lines)
    if i % 10 == 6:
        lines = ['WIP monitor log', 'Project ' + project, 'Shift review']
        for e in entries:
            lines.append('[' + e['item_id'] + '] ' + e['instruction'] + ' (revision ' + e['rev_cue'] + ', status ' + e['status_cue'] + ')')
        return nl.join(lines)
    if i % 10 == 7:
        lines = ['Project: ' + project, 'Feedback record', 'Record / Text / Decision / State']
        for e in entries:
            lines.append(' / '.join([e['item_id'], e['instruction'], e['rev_cue'], e['status_cue']]))
        return nl.join(lines)
    if i % 10 == 8:
        lines = ['Project ' + project, 'Monitor review memo', 'To: production desk']
        for e in entries:
            lines.append(e['item_id'] + ' - ' + e['instruction'] + ' - ' + e['rev_cue'] + ' - ' + e['status_cue'])
        return nl.join(lines)
    lines = ['Project: ' + project, 'Dashboard export: WIP feedback', 'item_id|instruction|revision|status']
    for e in entries:
        lines.append('|'.join([e['item_id'], e['instruction'], e['rev_cue'], e['status_cue']]))
    return nl.join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    for i in range(args.per_task):
        project, entries = make_entries(args.seed, i)
        facts_items = []
        for e in entries:
            facts_items.append({
                'item_id': e['item_id'],
                'instruction': e['instruction'],
                'revision_needed': e['revision_needed'],
                'status': e['status']
            })
        row = {
            'id': 'v-1134-' + str(i).zfill(2),
            'sample_no': SAMPLE_NO,
            'input': render(i, project, entries),
            'facts': {
                'project': project,
                'feedback_items': facts_items
            }
        }
        print(json.dumps(row))

if __name__ == '__main__':
    main()
