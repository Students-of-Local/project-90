#!/usr/bin/env python3
# Blind validation cases: design packets that hand test specifications to QA staff.
import argparse
import hashlib
import json
import sys

NL = chr(10)
AREAS = ['combat', 'multiplayer', 'menus', 'audio', 'rendering']
AREA_CUES = {
    'combat': ['combat', 'weapons', 'damage'],
    'multiplayer': ['multiplayer', 'matchmaking', 'online co-op'],
    'menus': ['menus', 'UI', 'HUD'],
    'audio': ['audio', 'sound', 'music'],
    'rendering': ['rendering', 'graphics', 'lighting'],
}
CHG_CUES = {
    'new': ['new feature', 'brand new'],
    'modified': ['modified', 'reworked', 'tuned'],
    'bugfix': ['bugfix', 'bug fix'],
}
TITLES = {
    'combat': ['Ember lance cadence', 'Parry window', 'Shield brace', 'Crossbow reload', 'Armor threshold'],
    'multiplayer': ['Lobby party invites', 'Ranked queue timer', 'Host migration', 'Squad ready check', 'Region picker'],
    'menus': ['Settings page tabs', 'Inventory grid sorting', 'Pause screen layout', 'Loadout picker', 'Glyph prompts'],
    'audio': ['Footstep mix', 'Cave loops', 'Voice ducking', 'Boss stingers', 'Reverb zones'],
    'rendering': ['Shadow cascades', 'Water reflections', 'Fog volumes', 'Foliage fade', 'Bloom curve'],
}
FIRST = ['Mara', 'Ellen', 'Jonah', 'Ruth', 'Caleb', 'Ingrid', 'Felix', 'Nora', 'Hugo', 'Adele', 'Soren', 'Lila', 'Owen', 'Petra', 'Nico', 'Willa', 'Ezra', 'Thea', 'Ivan', 'Greta']
LAST = ['Ellison', 'Kerr', 'Pacheco', 'Nowak', 'Duval', 'Sato', 'Berg', 'Okoye', 'Marlow', 'Vogel', 'Herrera', 'Lind', 'Costa', 'Abebe', 'Novak', 'Shaw', 'Ibarra', 'Holm', 'Paredes', 'Krantz']
PREFIXES = ['QL', 'HV', 'NX', 'BR', 'CP', 'MK', 'RD', 'YL', 'JS', 'WF', 'OA', 'ZN']
STORES = ['PC', 'PlayStation', 'Xbox', 'Switch', 'Steam Deck', 'iOS']
STUDIOS = ['Lantern Yard', 'Copper Finch', 'Glass Orchard', 'North Wharf', 'Paper Kettle', 'Oddment Row', 'Sable Circuit', 'Bramble Gate', 'Red Loom', 'Hollow Kiln']
PROJECTS = ['Cedar Cart', 'Amber Ferry', 'Little Harbor', 'Quiet Annex', 'Round Spool', 'Bright Keel', 'Maple Cask', 'Silver Tram', 'Kindling Post', 'Marble Step']
SLIPS = ['alpha', 'bravo', 'charlie', 'delta', 'echo', 'foxtrot', 'golf', 'hotel', 'india', 'juliet']
STATUSES = ['ready', 'staged', 'queued', 'landed']
ASIDES = [
    'Design asked for plain language in the specification.',
    'The producer wants the packet kept in listed order.',
    'Polish comments stay off this packet.',
    'Save data from the prior drop should still load.',
    'The narrative team has no stake in this ticket.',
]
BANNERS = [
    'MINUTES of the design review',
    'LETTER from the design desk',
    'CHANGELOG for the certification pass',
    'QUESTIONNAIRE filled by design',
    'WHITEBOARD transcription',
    'DIFF NOTE against the prior drop',
    'WIKI page on the studio intranet',
    'CHANNEL THREAD copied for the packet',
    'APPENDIX to the milestone brief',
    'CODEBOOK and raw register',
]
PURPOSES = [
    'These minutes record that design provided test specifications to the quality assurance staff.',
    'This letter files test specifications with the quality assurance staff.',
    'This changelog is how design handed test specifications to the quality assurance staff.',
    'Answers below are the test specifications design prepared for the quality assurance staff.',
    'Notes from the wall where design drafted test specifications for the quality assurance staff.',
    'Comparison note that design sent as test specifications for the quality assurance staff.',
    'Intranet page holding test specifications design issued for the quality assurance staff.',
    'Channel copy of test specifications design wrote for the quality assurance staff.',
    'Appendix where design submitted test specifications to the quality assurance staff.',
    'Register packet of test specifications design passed to the quality assurance staff.',
]
MESS = [
    'The review started late because the build machine was rebooting.',
    'A paragraph about cafeteria seating was struck from this letter.',
    'Someone had pasted a grocery reminder here and it was deleted.',
    'An answer about office chairs was left blank on purpose.',
    'A doodle in the corner of the board was not transcribed.',
    'The diff tool also flagged whitespace and that noise was ignored.',
    'An old heading about the company picnic was removed from this page.',
    'Some hellos at the top of the channel were not part of the packet.',
    'A cover sheet about printer toner was stapled on and then pulled.',
    'A comment about the hallway plant was stripped from the register.',
]
GUIDES = [
    'In each minute, the roster sentence is the hardware total and the live figure is the only crash total that counts.',
    'In each paragraph, read the roster sentence as the hardware total and the live figure as the only crash total that counts.',
    'In each entry, the roster sentence is the hardware total and the live figure is the only crash total that counts.',
    'In each response, the roster sentence is the hardware total and the live figure is the only crash total that counts.',
    'On each wall note, the roster sentence is the hardware total and the live figure is the only crash total that counts.',
    'In each hunk, the roster sentence is the hardware total and the live figure is the only crash total that counts.',
    'In each section, the roster sentence is the hardware total and the live figure is the only crash total that counts.',
    'In each post, the roster sentence is the hardware total and the live figure is the only crash total that counts.',
    'In each clause, the roster sentence is the hardware total and the live figure is the only crash total that counts.',
    'Each register row states the hardware total in the roster sentence and the only crash total that counts in the live figure. Closed defects and minor visual notes are a side pile.',
]
LEADS = ['Minute', 'Paragraph', 'Entry', 'Response', 'Wall note', 'Hunk', 'Section', 'Post', 'Clause', 'Register row']
ORDS = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
ORDERS = [
    ('area', 'change', 'plat', 'crash'),
    ('crash', 'plat', 'change', 'area'),
    ('change', 'area', 'crash', 'plat'),
    ('plat', 'crash', 'area', 'change'),
    ('area', 'plat', 'change', 'crash'),
    ('change', 'crash', 'plat', 'area'),
    ('plat', 'area', 'crash', 'change'),
    ('crash', 'area', 'plat', 'change'),
    ('area', 'crash', 'change', 'plat'),
    ('change', 'plat', 'area', 'crash'),
]
AREA_TMPL = [
    'The area word on the sheet is {cue}.',
    'Area wording: {cue}.',
    'Sheet area reads {cue}.',
    'Filed under area {cue}.',
    'Area cell shows {cue}.',
]
CHANGE_TMPL = [
    'The change column reads {shown}.',
    'Change wording is {shown}.',
    'Change cell shows {shown}.',
    'Recorded change: {shown}.',
    'The change is recorded as {shown}.',
]
PLAT_TMPL = [
    'Certification must exercise {names}, so the roster is {pphrase}.',
    'Hardware listed for the pass: {names}. The roster is {pphrase}.',
    'Run the pass on {names}. That roster is {pphrase}.',
    'The named boxes are {names}, and the roster is {pphrase}.',
    'Signoff covers {names} and the roster is {pphrase}.',
]
CRASH_TMPL = [
    'Triage set aside {closed} closed defects and {minor} minor visual notes, and the live figure is {cphrase}.',
    'Set aside {closed} closed defects and {minor} minor visual notes from the old list. The live figure is {cphrase}.',
    'The old list holds {closed} closed defects plus {minor} minor visual notes. The live figure is {cphrase}.',
    'Ignore {closed} closed defects and {minor} minor visual notes. The live figure is {cphrase}.',
    'Side records show {closed} closed defects and {minor} minor visual notes. The live figure is {cphrase}.',
]
BLUEPRINTS = [
    [('menus', 'bugfix', 1, 0), ('combat', 'new', 4, 0)],
    [('combat', 'new', 5, 0), ('rendering', 'bugfix', 1, 3)],
    [('rendering', 'bugfix', 1, 2), ('audio', 'modified', 3, 0)],
    [('audio', 'modified', 4, 0), ('multiplayer', 'new', 2, 2)],
    [('combat', 'bugfix', 3, 0), ('menus', 'modified', 2, 1), ('audio', 'new', 1, 0)],
    [('rendering', 'modified', 6, 0), ('rendering', 'bugfix', 2, 4), ('multiplayer', 'new', 3, 0), ('combat', 'modified', 1, 1), ('menus', 'bugfix', 4, 0)],
    [('audio', 'modified', 3, 0), ('menus', 'bugfix', 2, 0)],
    [('multiplayer', 'new', 2, 1), ('rendering', 'new', 4, 0)],
    [('menus', 'bugfix', 4, 2), ('combat', 'new', 1, 0), ('audio', 'bugfix', 5, 0)],
    [('rendering', 'new', 3, 0), ('multiplayer', 'modified', 2, 0), ('combat', 'bugfix', 6, 0)],
]
BANNED_BITS = ('sits in the', 'Feature list follows', '=== Document', 'QA contact:', 'Design note:')


class Rng:
    def __init__(self, seed, n):
        self.acc = hashlib.sha256(f'{seed}-{n}'.encode()).digest()
        self.buf = self.acc
        self.pos = 0

    def _more(self):
        self.acc = hashlib.sha256(self.acc).digest()
        self.buf += self.acc

    def nxt(self, k):
        while self.pos + 4 > len(self.buf):
            self._more()
        val = int.from_bytes(self.buf[self.pos:self.pos + 4], 'big')
        self.pos += 4
        return val % k

    def pick(self, seq):
        return seq[self.nxt(len(seq))]


def has_phrase(text, phrase, ignore_case=False):
    hay = text.lower() if ignore_case else text
    needle = phrase.lower() if ignore_case else phrase
    start = 0
    while True:
        i = hay.find(needle, start)
        if i < 0:
            return False
        before = hay[i - 1] if i else ' '
        after_at = i + len(needle)
        after = hay[after_at] if after_at < len(hay) else ' '
        if not (before.isalnum() or before == '_') and not (after.isalnum() or after == '_'):
            return True
        start = i + 1


def has_number(text, number):
    token = str(number)
    start = 0
    while True:
        i = text.find(token, start)
        if i < 0:
            return False
        before = text[i - 1] if i else ' '
        after_at = i + len(token)
        after = text[after_at] if after_at < len(text) else ' '
        start = i + 1
        if before.isdigit() or after.isdigit() or before == '.' or after == '.':
            continue
        if before == ',' or after == ',':
            continue
        if before == '-':
            sign_before = text[i - 2] if i >= 2 else ' '
            if not sign_before.isalnum():
                continue
        return True


def people(rng):
    fi = rng.nxt(len(FIRST))
    li = rng.nxt(len(LAST))
    fj = rng.nxt(len(FIRST) - 1)
    if fj >= fi:
        fj += 1
    lj = rng.nxt(len(LAST) - 1)
    if lj >= li:
        lj += 1
    qa = FIRST[fi] + ' ' + LAST[li]
    designer = FIRST[fj] + ' ' + LAST[lj]
    return qa, designer


def make_label(rng, kind):
    a = 1 + rng.nxt(4)
    b = 1 + rng.nxt(9)
    c = 1 + rng.nxt(9)
    d = 1 + rng.nxt(8)
    big = 1000 + rng.nxt(9000)
    mid = 12 + rng.nxt(28)
    stage = 20 + rng.nxt(70)
    week = 20 + rng.nxt(40)
    if kind == 0:
        return 'Milestone ' + str(mid)
    if kind == 1:
        return 'Preview ' + str(a) + '.' + str(b) + '-rc' + str(d)
    if kind == 2:
        return 'Canary ' + str(a) + '.' + str(b) + '.' + str(c) + '-a' + str(d)
    if kind == 3:
        return 'Snapshot ' + str(big)
    if kind == 4:
        return 'Staging ' + str(stage)
    if kind == 5:
        return 'Release ' + str(a) + '.' + str(b) + '.' + str(c)
    if kind == 6:
        return 'Patch ' + str(a) + '.' + str(b) + '.' + str(c) + '-rev' + str(d)
    if kind == 7:
        return 'Weekly ' + str(week)
    if kind == 8:
        return 'Drop ' + str(a) + '.' + str(b) + '-beta' + str(d)
    return 'Kit ' + str(a) + '.' + str(b) + '.' + str(c) + '-rc' + str(d)


def take_title(rng, area, used):
    pool = TITLES[area]
    start = rng.nxt(len(pool))
    for step in range(len(pool)):
        title = pool[(start + step) % len(pool)]
        if title not in used:
            used.add(title)
            return title
    title = pool[start] + ' extra'
    used.add(title)
    return title


def take_id(rng, used):
    for _ in range(30):
        fid = rng.pick(PREFIXES) + '-' + str(100 + rng.nxt(900))
        if fid not in used:
            used.add(fid)
            return fid
    fid = 'ZZ-' + str(100 + len(used))
    used.add(fid)
    return fid


def change_shown(cue):
    if cue in ('new feature', 'bugfix', 'bug fix'):
        return 'a ' + cue
    return cue


def build_features(rng, blueprint):
    used_ids = set()
    used_titles = set()
    features = []
    for area, change, platforms, crashes in blueprint:
        features.append({
            'feature_id': take_id(rng, used_ids),
            'area': area,
            'change_type': change,
            'platform_count': platforms,
            'open_crash_bugs': crashes,
            '_cue_a': rng.pick(AREA_CUES[area]),
            '_cue_c': rng.pick(CHG_CUES[change]),
            '_title': take_title(rng, area, used_titles),
            '_closed': 8 + rng.nxt(8),
            '_minor': 8 + rng.nxt(8),
            '_status': rng.pick(STATUSES),
            '_aside': rng.pick(ASIDES),
        })
    ids = [item['feature_id'] for item in features]
    if len(ids) >= 2 and ids == sorted(ids):
        features[-1], features[-2] = features[-2], features[-1]
    return features


def sentence_bits(feature, kind):
    style = kind % 5
    names = ', '.join(STORES[:feature['platform_count']])
    if feature['platform_count'] == 1:
        pphrase = str(feature['platform_count']) + ' platform'
    else:
        pphrase = str(feature['platform_count']) + ' platforms'
    if feature['open_crash_bugs'] == 1:
        cphrase = '1 open crash bug'
    else:
        cphrase = str(feature['open_crash_bugs']) + ' open crash bugs'
    return {
        'area': AREA_TMPL[style].format(cue=feature['_cue_a']),
        'change': CHANGE_TMPL[style].format(shown=change_shown(feature['_cue_c'])),
        'plat': PLAT_TMPL[style].format(names=names, pphrase=pphrase),
        'crash': CRASH_TMPL[style].format(closed=feature['_closed'], minor=feature['_minor'], cphrase=cphrase),
    }


def feature_block(feature, kind, index):
    bits = sentence_bits(feature, kind)
    body = ' '.join(bits[key] for key in ORDERS[kind])
    lead = LEADS[kind] + ' ' + ORDS[index] + '.'
    ident = 'Ticket ' + feature['feature_id'] + ' (' + feature['_title'] + ').'
    tail = 'Board status: ' + feature['_status'] + '. ' + feature['_aside']
    return lead + ' ' + ident + ' ' + body + ' ' + tail


def add_header(lines, kind, qa, designer, label, purpose, guide):
    recipient = [
        'Quality assurance staff recipient:',
        qa,
        'Address test specifications to ' + qa + '.',
    ]
    build = ['Build name:', label]
    prepared = ['Prepared by ' + designer + ' on the design desk.']
    order = ['Keep the tickets in the order written.']
    if kind % 3 == 0:
        groups = [recipient, [purpose], build, prepared, order, [guide]]
    elif kind % 3 == 1:
        groups = [[purpose], build, recipient, prepared, order, [guide]]
    else:
        groups = [build, [purpose], prepared, recipient, order, [guide]]
    for group in groups:
        lines.extend(group)
        lines.append('')


def render(kind, rng, qa, designer, label, features):
    lines = []
    if kind == 0:
        lines.append(qa)
        lines.append('')
    lines.append(BANNERS[kind])
    lines.append('Studio: ' + rng.pick(STUDIOS))
    lines.append('Project: ' + rng.pick(PROJECTS))
    lines.append('Slip: ' + SLIPS[kind])
    lines.append(MESS[kind])
    lines.append('')
    add_header(lines, kind, qa, designer, label, PURPOSES[kind], GUIDES[kind])
    for index, feature in enumerate(features):
        lines.append(feature_block(feature, kind, index))
        lines.append('')
    lines.append('End of packet. Quality assurance staff should treat this as the test specification source.')
    lines.append('The build name to carry onto the specification is listed again below.')
    lines.append(label)
    lines.append('The staff recipient is listed again below.')
    lines.append(qa)
    return NL.join(lines).strip() + NL


def facts_of(label, qa, features):
    clean = []
    for feature in features:
        clean.append({
            'feature_id': feature['feature_id'],
            'area': feature['area'],
            'change_type': feature['change_type'],
            'platform_count': feature['platform_count'],
            'open_crash_bugs': feature['open_crash_bugs'],
        })
    return {'build_label': label, 'qa_lead': qa, 'features': clean}


def audit_row(text, features, facts):
    if not has_phrase(text, facts['build_label']) or not has_phrase(text, facts['qa_lead']):
        return 'header missing'
    for bit in BANNED_BITS:
        if bit in text:
            return 'practice layout'
    allowed = set()
    for feature in features:
        allowed.add(feature['_cue_a'])
        allowed.add(feature['_cue_c'])
        if not has_phrase(text, feature['feature_id']):
            return 'missing id'
        if not has_phrase(text, feature['_cue_a'], True) or not has_phrase(text, feature['_cue_c'], True):
            return 'missing cue'
        if not has_number(text, feature['platform_count']) or not has_number(text, feature['open_crash_bugs']):
            return 'missing number'
        if not has_number(text, feature['_closed']) or not has_number(text, feature['_minor']):
            return 'missing distractor'
    catalog = []
    for group in list(AREA_CUES.values()) + list(CHG_CUES.values()):
        catalog.extend(group)
    for cue in catalog:
        if has_phrase(text, cue, True) and cue not in allowed:
            return 'extra cue ' + cue
    return None


def make_row(seed, n):
    kind = n % 10
    rng = Rng(seed, n)
    qa, designer = people(rng)
    label = make_label(rng, kind)
    features = build_features(rng, BLUEPRINTS[kind])
    text = render(kind, rng, qa, designer, label, features)
    facts = facts_of(label, qa, features)
    problem = audit_row(text, features, facts)
    if problem:
        sys.stderr.write('gen_validation audit ' + str(n) + ': ' + problem + NL)
        sys.exit(1)
    return {'id': 'v-t317-' + f'{n:02d}', 'sample_no': 317, 'input': text, 'facts': facts}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True)
    args = parser.parse_args()
    seen = set()
    seen_ids = set()
    for n in range(args.per_task):
        row = make_row(args.seed, n)
        key = ' '.join(row['input'].lower().split())
        if key in seen or row['id'] in seen_ids or not row['id'].startswith('v-'):
            sys.stderr.write('gen_validation duplicate input' + NL)
            sys.exit(1)
        seen.add(key)
        seen_ids.add(row['id'])
        sys.stdout.write(json.dumps(row, ensure_ascii=False) + NL)


if __name__ == '__main__':
    main()
