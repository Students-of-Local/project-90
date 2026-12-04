import argparse
import hashlib
import json
import sys

SAMPLE_NO = 317

ONE = ['Saltglass', 'Northmill', 'Kilnward', 'Spirebound']
TWO = [
    'Paper Kite', 'Red Orchard', 'Brass Lantern', 'Quiet Spire', 'Cinder Wharf',
    'Amber Tram', 'Silver Acre', 'Hollow Kiln', 'Marble Yard', 'Green Cart',
]
THREE = ['Low Tide Market', 'Ivory Circuit Line', 'Dust Chorus Hall', 'Bright Wagon Road']
NAMES = [
    'Glassline Parry', 'Map Pin Clustering', 'Satchel Auto Stack', 'Banner Frame Scale',
    'Relic Price Drift', 'Night Patrol Loop', 'Palette Swap Wheel', 'Vault Stamp Sync',
    'Duel Interrupt', 'Route Marker Fade', 'Crate Trade Board', 'Whisper Net Queue',
    'File Stamp Repair', 'Compass Ribbon', 'Millstone Cadence', 'Scout Marker Ping',
    'Ledger Rounding', 'Portrait Frame Crop', 'Campfire Loop', 'Spindle Lift Chain',
    'Copper Gate Latch', 'Granite Step Plate', 'Willow Basket Sort', 'Flint Arrow Rest',
    'Pebble Skip Toss', 'Linen Cape Tint', 'Moss Stair Rail', 'Quartz Dial Turn',
    'Cedar Rack Slide', 'Umber Cloak Hem', 'Birch Canteen Cap', 'Slate Token Tray',
    'Nettle Trap Line', 'Coral Marker Buoy', 'Plowshare Charm', 'Inkpot Stamp Row',
    'Thistle Path Fork', 'Wicker Float Drum', 'Gable Shutter Pull', 'Anvil Spark Guard',
    'Trestle Bolt Set', 'Cask Lid Hinge', 'Rafter Peg Walk', 'Loom Shuttle Path',
    'Quill Notch Cut', 'Bramble Wall Gap', 'Fiddle Peg Box', 'Tin Bell Motif',
]
PREFIXES = ['QX', 'BN', 'VR', 'MK', 'JD', 'PL', 'WC', 'RS', 'GN', 'HK', 'TD', 'YM']
OWNERS = ['R. Pell', 'Mara Quinn', 'Owen Holt', 'L. Voss', 'Ned Park']
ROOMS = ['Maple room', 'East desk', 'Lamp hall', 'Porter alcove']
MILESTONES = ['Marrow milestone', 'Aspen milestone', 'Porter milestone', 'Hinge milestone']

AREA_CUES = {
    'combat': ['combat', 'weapons', 'enemy AI'],
    'interface': ['menu', 'HUD', 'interface'],
    'audio': ['audio', 'sound', 'music'],
    'multiplayer': ['multiplayer', 'matchmaking', 'online co-op'],
    'economy': ['economy', 'shop', 'currency'],
    'save_data': ['save data', 'save file', 'cloud save'],
}
CHANGE_CUES = {
    'new_feature': ['new feature', 'newly added'],
    'rework': ['reworked', 'redesigned'],
    'bug_fix': ['bug fix', 'defect fix'],
}
RISK_CUES = {'high': ['high risk'], 'medium': ['medium risk'], 'low': ['low risk']}
SCOPE_CUES = {
    'in_build': ['in build', 'included in this build'],
    'deferred': ['deferred', 'cut from this build'],
}

SCENARIOS = [
    [('save_data', 'bug_fix', 'low', 'in_build', 1, 1)],
    [
        ('combat', 'new_feature', 'high', 'in_build', 4, 3),
        ('interface', 'rework', 'medium', 'in_build', 2, 2),
        ('audio', 'bug_fix', 'low', 'deferred', 3, 1),
        ('multiplayer', 'new_feature', 'medium', 'in_build', 5, 2),
        ('economy', 'rework', 'high', 'deferred', 2, 4),
        ('save_data', 'bug_fix', 'medium', 'in_build', 6, 3),
        ('combat', 'rework', 'low', 'in_build', 1, 4),
        ('interface', 'new_feature', 'low', 'deferred', 3, 2),
    ],
    [
        ('combat', 'new_feature', 'high', 'deferred', 4, 2),
        ('interface', 'rework', 'medium', 'deferred', 3, 3),
        ('audio', 'bug_fix', 'low', 'deferred', 2, 1),
        ('economy', 'new_feature', 'medium', 'deferred', 5, 2),
    ],
    [
        ('combat', 'new_feature', 'high', 'in_build', 5, 2),
        ('interface', 'new_feature', 'high', 'in_build', 3, 3),
        ('audio', 'new_feature', 'high', 'in_build', 4, 1),
        ('multiplayer', 'new_feature', 'high', 'in_build', 2, 4),
    ],
    [
        ('combat', 'new_feature', 'medium', 'in_build', 3, 2),
        ('interface', 'rework', 'high', 'in_build', 4, 2),
        ('audio', 'bug_fix', 'medium', 'in_build', 2, 3),
        ('multiplayer', 'rework', 'low', 'in_build', 1, 5),
        ('economy', 'bug_fix', 'low', 'in_build', 6, 1),
    ],
    [
        ('audio', 'rework', 'medium', 'in_build', 3, 4),
        ('economy', 'new_feature', 'high', 'deferred', 2, 2),
    ],
    [
        ('combat', 'new_feature', 'high', 'in_build', 9, 8),
        ('audio', 'bug_fix', 'low', 'in_build', 1, 8),
        ('economy', 'rework', 'medium', 'in_build', 8, 7),
        ('multiplayer', 'bug_fix', 'high', 'deferred', 9, 9),
        ('save_data', 'new_feature', 'low', 'in_build', 2, 2),
        ('interface', 'rework', 'high', 'in_build', 6, 5),
    ],
    [
        ('save_data', 'bug_fix', 'low', 'in_build', 2, 3),
        ('combat', 'new_feature', 'high', 'deferred', 7, 2),
        ('interface', 'rework', 'high', 'deferred', 4, 4),
    ],
    [
        ('multiplayer', 'new_feature', 'low', 'in_build', 3, 3),
        ('save_data', 'rework', 'medium', 'in_build', 4, 1),
        ('economy', 'bug_fix', 'high', 'in_build', 2, 5),
        ('combat', 'bug_fix', 'medium', 'deferred', 5, 5),
        ('interface', 'new_feature', 'high', 'in_build', 1, 2),
        ('audio', 'rework', 'low', 'deferred', 2, 2),
        ('multiplayer', 'rework', 'high', 'in_build', 7, 1),
    ],
    [
        ('save_data', 'new_feature', 'medium', 'in_build', 5, 1),
        ('audio', 'bug_fix', 'low', 'in_build', 8, 1),
        ('interface', 'rework', 'medium', 'deferred', 1, 1),
        ('economy', 'new_feature', 'low', 'in_build', 3, 4),
        ('combat', 'bug_fix', 'high', 'in_build', 2, 6),
    ],
]


def draw(seed, n):
    return int.from_bytes(hashlib.sha256(f"{seed}-{n}".encode()).digest()[:8], 'big')


def slot(row, attempt, k):
    return row * 1000 + attempt * 250000 + k


def phrase(table, value, seed, row, attempt, fi, k):
    options = table[value]
    pick = draw(seed, slot(row, attempt, 400 + fi * 8 + k))
    return options[(pick + row + fi) % len(options)]


def title_for(seed, row, attempt):
    kind = row % 10
    pool = ONE if kind in (0, 7) else THREE if kind == 9 else TWO
    return pool[draw(seed, slot(row, attempt, 6)) % len(pool)]


def build_for(seed, row, attempt):
    major = draw(seed, slot(row, attempt, 3)) % 13
    minor = draw(seed, slot(row, attempt, 4)) % 21
    patch = draw(seed, slot(row, attempt, 5)) % 35
    return f'{major}.{minor}.{patch}'


def feature_block(style, feat, cues):
    ident = feat['feature_id']
    name = feat['feature_name']
    area = cues['area']
    change = cues['change']
    risk = cues['risk']
    scope = cues['scope']
    crit = str(feat['criteria_count'])
    plat = str(feat['platform_count'])
    if style == 0:
        return '\n'.join([
            f'Record {ident}',
            f'Working name: {name}',
            f'Discipline phrase: {area}',
            f'Change phrase: {change}',
            f'Risk phrase: {risk}',
            f'Schedule phrase: {scope}',
            f'The record lists {crit} acceptance criteria.',
            f'The record names {plat} platforms.',
        ])
    if style == 1:
        return '\n'.join([
            name,
            f'Identifier {ident}',
            f'{plat} platforms sit on the matrix for this entry.',
            f'{crit} acceptance criteria sit on the sheet for this entry.',
            f'Schedule line: {scope}',
            f'Risk line: {risk}',
            f'Change line: {change}',
            f'Discipline line: {area}',
        ])
    if style == 2:
        return (
            f'{name}, {ident}, {scope}, {risk}, {change}, {area}, '
            f'{crit} acceptance criteria, {plat} platforms'
        )
    if style == 3:
        return '\n'.join([
            f'== {ident} ==',
            f'{name} belongs with {area}.',
            f'We recorded it as {change}, rated {risk}, and the schedule reads {scope}.',
            f'Writers left {crit} acceptance criteria.',
            f'The pass list has {plat} platforms.',
        ])
    if style == 4:
        return (
            f'I logged {ident} as {name}. '
            f'It lives in {area}. '
            f'Today it is {change}. '
            f'I called it {risk}. '
            f'The schedule reads {scope}. '
            f'I wrote {crit} acceptance criteria. '
            f'I listed {plat} platforms.'
        )
    if style == 5:
        return '\n'.join([
            f'Ticket {ident}',
            f'Summary {name}',
            f'Area tag {area}',
            f'Change tag {change}',
            f'Risk tag {risk}',
            f'Scope tag {scope}',
            f'Before signoff the ticket shows {crit} acceptance criteria.',
            f'Before signoff the ticket shows {plat} platforms.',
        ])
    if style == 6:
        return (
            f'* {ident} / {name} / {plat} platforms / {crit} acceptance criteria / '
            f'{scope} / {area} / {risk} / {change}'
        )
    if style == 7:
        return '\n'.join([
            f'*{name}* code {ident}',
            f'group -> {area}',
            f'change -> {change}',
            f'rating -> {risk}',
            f'schedule -> {scope}',
            f'criteria on the card: {crit} acceptance criteria',
            f'platforms on the card: {plat} platforms',
        ])
    if style == 8:
        return '\n'.join([
            'Row start',
            f'Name cell {name}',
            f'Code cell {ident}',
            f'Change cell {change}',
            f'Group cell {area}',
            f'Schedule cell {scope}',
            f'Rating cell {risk}',
            f'Criteria cell shows {crit} acceptance criteria',
            f'Platform cell shows {plat} platforms',
            'Row end',
        ])
    return '\n'.join([
        f'Block code {ident}',
        f'Player-facing name {name}',
        f'Whether it ships: {scope}',
        f'Designer rating: {risk}',
        f'What changed: {change}',
        f'Owning group: {area}',
        f'How many acceptance criteria are written down: {crit}',
        f'How many platforms are in the pass: {plat}',
    ])


def document(style, title, build, owner, room, milestone, blocks):
    if style == 0:
        head = (
            'From: Design desk, Northglass\n'
            'To: Quality assurance staff\n'
            'Subject: Test specifications for the candidate\n\n'
            f'The game on the cover sheet is {title}.\n'
            f'The build stamped on the candidate is {build}.\n'
            f'Milestone on the binder: {milestone}.\n'
            f'Prepared by {owner} in the {room}.\n'
            'Please prepare test specifications from the records below. '
            'An earlier draft was discarded. Art still owes the portrait pass.\n'
        )
        foot = 'End of memo.'
        gap = '\n\n'
    elif style == 1:
        head = (
            'Design review minutes\n'
            'Attendees: design chair, quality assurance staff, producer\n'
            f'Game title entered in the binder: {title}\n'
            f'Build entered in the binder: {build}\n'
            f'Milestone discussed: {milestone}\n'
            f'Notes taken by {owner}. Spot: {room}.\n'
            'The group walked the change register so test specifications can be prepared.\n'
        )
        foot = 'Minutes closed.'
        gap = '\n---\n'
    elif style == 2:
        head = (
            'FEATURE REGISTER EXPORT\n'
            f'Product name: {title}\n'
            f'Candidate build: {build}\n'
            'Column order this week: name, code, schedule, rating, change, group, '
            'acceptance criteria, platforms.\n'
            'Quality assurance staff take test specifications from this export.\n'
            'A localization read is still open.\n'
            f'Prepared by {owner} at the {room}. Milestone: {milestone}.\n'
        )
        foot = 'End of export.'
        gap = '\n'
    elif style == 3:
        head = (
            f'= {title} =\n'
            'Design binder page for quality assurance staff\n'
            f'Candidate {build} is the build under review.\n'
            f'Milestone heading: {milestone}.\n'
            f'Page kept by {owner}. Copied in the {room}.\n'
            'Turn each section below into test specifications. The portrait pass is not on this page.\n'
        )
        foot = 'End of page.'
        gap = '\n\n'
    elif style == 4:
        head = (
            'Designer notebook extract\n'
            f'Cover name: {title}\n'
            f'Corner stamp: {build}\n'
            f'I am writing this during {milestone} for quality assurance staff.\n'
            f'If I am out, {owner} has the {room} copy.\n'
            'These entries are the change list to turn into test specifications.\n'
        )
        foot = 'Notebook stops here.'
        gap = '\n\nPortrait pass still open.\n\n'
    elif style == 5:
        head = (
            'Lane tracker export\n'
            f'Handoff bundle for {title}\n'
            f'Engineering build {build}\n'
            f'Bundle owner {owner}. Filed from the {room}.\n'
            f'Tagged to {milestone}.\n'
            'Quality assurance staff still need test specifications for every ticket in this bundle.\n'
            'Do not use the discarded draft.\n'
        )
        foot = 'End of ticket bundle.'
        gap = '\n\n'
    elif style == 6:
        head = (
            'Producer checklist\n'
            f'Commercial title {title}\n'
            f'Build column {build}\n'
            f'Checklist owner: {owner}. Walked in the {room}.\n'
            f'Milestone line: {milestone}.\n'
            'Order on each mark: code, name, platforms, acceptance criteria, schedule, group, rating, change.\n'
            'Quality assurance staff will write test specifications from the marks.\n'
        )
        foot = 'Checklist stops here.'
        gap = '\n'
    elif style == 7:
        head = (
            'design-handoff channel\n'
            f'{title} / candidate {build}\n'
            f'{owner} posting from the {room} during {milestone}\n'
            'quality assurance staff: the lines below are the design change list, not the test specifications yet.\n'
            'The portrait pass is a separate thread.\n'
        )
        foot = 'End of channel log.'
        gap = '\n\n'
    elif style == 8:
        head = (
            'APPENDIX C\n'
            'Milestone design packet\n'
            f'Product {title}\n'
            f'Build column {build}\n'
            f'Packet assembled by {owner} for quality assurance staff.\n'
            f'Copied for the {room}. Milestone: {milestone}.\n'
            'Each row is one design change. Test specifications are still to be written.\n'
        )
        foot = 'End of appendix.'
        gap = '\n\n'
    else:
        head = (
            'INTERNAL WORKSHEET\n'
            f'The commercial name is {title}.\n'
            f'The version string is {build}.\n'
            f'Worksheet from {milestone}, filled by {owner} in the {room}.\n'
            'Quality assurance staff receive test specifications derived from these blocks.\n'
            'Localization has not read this page.\n'
        )
        foot = 'End of worksheet.'
        gap = '\n\n'
    return head + '\n' + gap.join(blocks) + '\n\n' + foot + '\n'


def make_case(seed, row, attempt):
    style = row % 10
    spec = SCENARIOS[style]
    title = title_for(seed, row, attempt)
    build = build_for(seed, row, attempt)
    owner = OWNERS[draw(seed, slot(row, attempt, 1)) % len(OWNERS)]
    room = ROOMS[draw(seed, slot(row, attempt, 2)) % len(ROOMS)]
    milestone = MILESTONES[draw(seed, slot(row, attempt, 7)) % len(MILESTONES)]
    used_names = set()
    used_ids = set()
    features = []
    blocks = []
    for i, (area, change, risk, scope, crit, plat) in enumerate(spec):
        start = draw(seed, slot(row, attempt, 100 + i * 40)) % len(NAMES)
        name = NAMES[start]
        for step in range(len(NAMES)):
            cand = NAMES[(start + step) % len(NAMES)]
            if cand not in used_names and cand != title:
                name = cand
                break
        used_names.add(name)
        pref = PREFIXES[draw(seed, slot(row, attempt, 100 + i * 40 + 1)) % len(PREFIXES)]
        num = 100 + draw(seed, slot(row, attempt, 100 + i * 40 + 2)) % 800
        ident = f'{pref}-{num}'
        guard = 0
        while ident in used_ids and guard < 800:
            num = 100 + (num - 100 + 1) % 800
            ident = f'{pref}-{num}'
            guard += 1
        used_ids.add(ident)
        feat = {
            'feature_id': ident,
            'feature_name': name,
            'area': area,
            'change_type': change,
            'risk': risk,
            'scope_status': scope,
            'criteria_count': crit,
            'platform_count': plat,
        }
        cues = {
            'area': phrase(AREA_CUES, area, seed, row, attempt, i, 3),
            'change': phrase(CHANGE_CUES, change, seed, row, attempt, i, 4),
            'risk': phrase(RISK_CUES, risk, seed, row, attempt, i, 5),
            'scope': phrase(SCOPE_CUES, scope, seed, row, attempt, i, 6),
        }
        features.append(feat)
        blocks.append(feature_block(style, feat, cues))
    facts = {'game_title': title, 'build_number': build, 'features': features}
    text = document(style, title, build, owner, room, milestone, blocks)
    return {
        'id': f'v-t317-{row:02d}',
        'sample_no': SAMPLE_NO,
        'input': text,
        'facts': facts,
    }


def build_rows(seed, per_task):
    rows = []
    seen = set()
    for row in range(per_task):
        attempt = 0
        item = make_case(seed, row, 0)
        while attempt <= 12:
            item = make_case(seed, row, attempt)
            key = ' '.join(item['input'].lower().split())
            attempt += 1
            if key not in seen:
                break
        seen.add(key)
        rows.append(item)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', required=True, type=int)
    args = parser.parse_args()
    for item in build_rows(args.seed, args.per_task):
        sys.stdout.write(json.dumps(item, ensure_ascii=False) + '\n')


if __name__ == '__main__':
    main()
