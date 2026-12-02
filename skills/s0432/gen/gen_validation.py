import argparse
import hashlib
import json
import sys

SAMPLE_NO = 432

CUES = {
    'yes': ['grounding verified', 'grounding passed'],
    'no': ['grounding not verified', 'grounding failed'],
}

NAMES = [
    'Cedar Flats Array',
    'Mill Road Canopy',
    'Harbor Lot West',
    'Oak School Roof',
    'West Field Tracker',
    'Pine Yard Carport',
    'Lake Annex Roof',
    'Depot Shed Array',
    'Orchard Lane Works',
    'Quarry Office Roof',
    'Elm Street Garage',
    'Maple Clinic Roof',
    'River Pump Field',
    'Bright Hall Canopy',
    'Lower Yard Tracker',
    'Stone Gate Array',
    'Willow Barn Roof',
    'Cinder Lot Shade',
    'North Pad Mount',
    'Silver Creek Carport',
    'Red Barn Shelter',
    'Little Mesa Mount',
    'Upper Pond Tracker',
    'Quiet Glen Canopy',
]

TEMPLATES = [
    'Closeout note for {name} shows panels installed {count} and {cue} on file.',
    'Status {cue} for project {name} with panels installed {count} at handover.',
    'Installed panel quantity {count} for {name} and the inspector marked {cue} in the packet.',
    'Punch list result {cue} on array {name} with {count} panels at commissioning.',
    'This inspection covers {name} with line item {cue} and panel quantity {count} before energizing.',
    'Site record {name} lists panels {count} and result {cue} in the field log.',
    'After review {cue} applies to the {count} panels belonging to {name} for the owner.',
    'Memo about {name} confirms {cue} and final panel count {count} for the inspector.',
    'Crew handed over {name} once {count} panels were mounted and {cue} at the walkthrough.',
    'Log entry {name} reports panels {count} with {cue} in the closeout file.',
]


def digest(seed, n):
    return hashlib.sha256(f"{seed}-{n}".encode()).digest()


def digest_int(seed, n):
    return int.from_bytes(digest(seed, n)[:4], 'big')


def shuffle(items, seed, n0):
    order = list(items)
    for i in range(len(order) - 1, 0, -1):
        j = digest_int(seed, n0 + i) % (i + 1)
        order[i], order[j] = order[j], order[i]
    return order


def assign_names(seed, n_rows):
    picked = shuffle(NAMES, seed, 20000)[:n_rows]
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
    k = 0
    while len(picked) < n_rows:
        name = f'Unit {alphabet[k % 24]}{alphabet[(k // 24) % 24]} Lot'
        k += 1
        if name not in picked:
            picked.append(name)
    return picked


def assign_values(seed, n_rows):
    if n_rows <= 0:
        return []
    if n_rows == 1:
        bit = digest(seed, 40000)[0] & 1
        return ['yes' if bit else 'no']
    low = 2 if n_rows >= 4 else 1
    high = n_rows - low
    no_count = low + digest_int(seed, 40001) % (high - low + 1)
    idxs = shuffle(list(range(n_rows)), seed, 41000)
    no_set = set(idxs[:no_count])
    return ['no' if i in no_set else 'yes' for i in range(n_rows)]


def assign_cues(seed, values):
    seen = {'yes': 0, 'no': 0}
    flip = {
        'yes': digest(seed, 50000)[0] & 1,
        'no': digest(seed, 50001)[0] & 1,
    }
    cues = []
    for i, value in enumerate(values):
        options = list(CUES[value])
        if flip[value]:
            options.reverse()
        k = seen[value]
        seen[value] = k + 1
        if k < len(options):
            cues.append(options[k])
        else:
            cues.append(options[digest(seed, 51000 + i)[0] % len(options)])
    return cues


def assign_counts(seed, n_rows):
    counts = []
    used = set()
    for i in range(n_rows):
        value = digest_int(seed, 30000 + i)
        kind = i % 5
        if kind == 0:
            count = 0
        elif kind == 1:
            count = 1
        elif kind == 2:
            count = -(1 + value % 15)
        elif kind == 3:
            count = 1000 + value % 9000
        else:
            count = 2 + value % 500
        while count in used:
            if count >= 0:
                count += 1
            else:
                count -= 1
        used.add(count)
        counts.append(count)
    return counts


def assign_templates(seed, n_rows):
    order = shuffle(list(range(len(TEMPLATES))), seed, 10000)
    chosen = []
    for i in range(n_rows):
        chosen.append(TEMPLATES[order[i % len(TEMPLATES)]])
    return chosen


def build(seed, n_rows):
    names = assign_names(seed, n_rows)
    values = assign_values(seed, n_rows)
    cues = assign_cues(seed, values)
    counts = assign_counts(seed, n_rows)
    templates = assign_templates(seed, n_rows)
    rows = []
    for i in range(n_rows):
        text = templates[i].format(name=names[i], count=counts[i], cue=cues[i])
        row = {
            'id': f'v-t432-{i:02d}',
            'sample_no': SAMPLE_NO,
            'input': text,
            'facts': {
                'project_name': names[i],
                'panel_count': counts[i],
                'grounding_verified': values[i],
            },
        }
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for row in build(args.seed, args.per_task):
        sys.stdout.write(json.dumps(row) + '\n')


if __name__ == '__main__':
    main()
