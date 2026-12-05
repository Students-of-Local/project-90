import argparse
import hashlib
import json
import sys

AUTHORS = [
    'Okafor, N.', 'Baptiste, R.', 'Lindqvist, A.', 'Haddad, S.',
    'Cole, J.', 'Ibarra, P.', 'Mensah, T.', 'Varga, K.',
    'Delacroix, M.', 'Nakamura, Y.', 'Petrov, L.', 'Achterberg, D.',
    'Ferreira, C.', 'Osborne, W.', 'Rahman, F.', 'Castellano, E.',
    'Thorne, B.', 'Underhill, G.', 'Marchetti, I.', 'Solberg, H.',
]

TITLES = [
    'Housing Debt in Mid-Sized Cities',
    'Eviction Courts and Tenants',
    'Rent Stress Panel Study',
    'Neighborhood Wealth Gaps',
    'Municipal Bond Structures',
    'Labor Supply Elasticities',
    'Coastal Erosion Modeling',
    'Soil Carbon Fluxes',
    'Phoneme Acquisition Timelines',
    'Coral Bleaching Thresholds',
    'Supply Chain Resilience',
    'Voting District Redistricting',
    'Antibiotic Resistance Patterns',
    'Glacial Melt Runoff',
    'Neural Coding in Songbirds',
    'Volcanic Ash Dispersion',
    'Wetland Nitrogen Budgets',
    'Quantum Dot Fabrication',
    'Rural Broadband Adoption',
    'Fungal Symbiosis Networks',
    'Semiconductor Yield Analysis',
    'Estuarine Salinity Gradients',
    'Machine Translation Error Types',
    'Postural Gait in Adolescents',
]

COURSE_CODES = [
    'SOC 410', 'BIOL 305', 'HIST 220', 'ECON 511', 'PSYC 340',
    'GEOL 415', 'PHYS 260', 'MUS 480', 'NURS 330', 'EDU 275',
    'ANTH 210', 'CHEM 360',
]

FORMATS = ['book', 'journal_article', 'report', 'website']
LEVELS = ['introductory', 'specialized']
AVAILS = ['in_library', 'not_held']

FORMAT_CUES = {
    'book': ['book', 'monograph', 'edited volume'],
    'journal_article': ['journal article', 'journal'],
    'report': ['report', 'white paper'],
    'website': ['website', 'web page', 'blog'],
}
LEVEL_CUES = {
    'introductory': ['introductory', 'beginner', 'general overview'],
    'specialized': ['specialized', 'advanced', 'research-level'],
}
AVAIL_CUES = {
    'in_library': ['in library', 'on shelf', 'available online'],
    'not_held': ['not held', 'not owned', 'no copy'],
}


def num(seed, key):
    return int.from_bytes(hashlib.sha256((seed + '|' + key).encode()).digest()[:8], 'big')


def pick(seed, key, options):
    return options[num(seed, key) % len(options)]


def render0(course, miny, maxe, srcs, seed):
    lines = [
        'NORTHFIELD COLLEGE LIBRARY - INSTRUCTOR COPY',
        'Reading Assignment Worksheet: ' + course,
        'Purpose: compile outside reading for the term.',
        'Date screen: only items published in ' + str(miny) + ' or later qualify.',
        'Capacity: the bibliography may hold at most ' + str(maxe) + ' readings.',
        '',
        'Catalog extract (shelf order):',
    ]
    for k, s in enumerate(srcs):
        lines.append(str(k + 1) + '. ' + s['author'] + ' ' + s['title'] + ' (' + str(s['year']) + '). material type: ' + s['_fc'] + '. reading level: ' + s['_lc'] + '. holdings: ' + s['_ac'] + '.')
    return '\n'.join(lines)


def render1(course, miny, maxe, srcs, seed):
    lines = [
        'From: course-reserves@northfield.example',
        'To: instructor',
        'Subject: catalog candidates for ' + course,
        '',
        'Hello,',
        'Here are the candidates I pulled for ' + course + '. Your rule was to keep only items from ' + str(miny) + ' forward, and the finished list cannot run past ' + str(maxe) + ' readings.',
        '',
    ]
    for k, s in enumerate(srcs):
        lines.append(str(k + 1) + ') ' + s['author'] + ' - ' + s['title'] + ' (' + str(s['year']) + '); this one is a ' + s['_fc'] + ', ' + s['_lc'] + ', and ' + s['_ac'] + '.')
    lines.append('')
    lines.append('Thanks, reserves desk')
    return '\n'.join(lines)


def render2(course, miny, maxe, srcs, seed):
    lines = [
        'BIBLIOGRAPHY PLANNING SHEET',
        'Course code: ' + course,
        'Eligibility floor: sources dated ' + str(miny) + ' or newer.',
        'Maximum readings permitted: ' + str(maxe) + '.',
        '',
        'Possible sources under consideration:',
    ]
    for s in srcs:
        lines.append('* ' + s['title'] + ' - ' + s['author'] + ', ' + str(s['year']) + '. Type: ' + s['_fc'] + '. Level: ' + s['_lc'] + '. Status: ' + s['_ac'] + '.')
    return '\n'.join(lines)


def render3(course, miny, maxe, srcs, seed):
    lines = [
        'COURSE PACKET - OUTSIDE READING COMPILATION',
        course,
        'Instructor note: cap the reading list at ' + str(maxe) + ' sources, and nothing dated before ' + str(miny) + ' is acceptable.',
        'Holdings pulled this morning:',
    ]
    for k, s in enumerate(srcs):
        lines.append('[' + str(k + 1) + '] ' + s['author'] + ', ' + s['title'] + ', ' + str(s['year']) + ' | ' + s['_fc'] + ' | ' + s['_lc'] + ' | ' + s['_ac'])
    return '\n'.join(lines)


def render4(course, miny, maxe, srcs, seed):
    lines = [
        'Reading Assignment File - ' + course,
        'To build the outside reading bibliography I must apply a date floor of ' + str(miny) + ' and stay within ' + str(maxe) + ' entries. The library forwarded these candidates:',
    ]
    for k, s in enumerate(srcs):
        if k == 0:
            lead = 'First, '
        elif k == len(srcs) - 1:
            lead = 'Finally, '
        else:
            lead = 'Also, '
        lines.append(lead + s['author'] + ' wrote ' + s['title'] + ' in ' + str(s['year']) + '; it is a ' + s['_fc'] + ' at the ' + s['_lc'] + ' level and its status is ' + s['_ac'] + '.')
    return '\n'.join(lines)


RENDERERS = [render0, render1, render2, render3, render4]


def build_row(seed, i):
    rs = seed + '-' + str(i)
    course = pick(rs, 'course', COURSE_CODES)
    miny = 2004 + num(rs, 'miny') % 16
    maxe = 1 + num(rs, 'maxe') % 3
    nsrc = 5 + num(rs, 'nsrc') % 4
    srcs = []
    for j in range(nsrc):
        author = pick(rs, 'a' + str(j), AUTHORS)
        title = pick(rs, 't' + str(j), TITLES)
        year = 1996 + num(rs, 'y' + str(j)) % 30
        fmt = pick(rs, 'f' + str(j), FORMATS)
        lvl = pick(rs, 'l' + str(j), LEVELS)
        av = pick(rs, 'v' + str(j), AVAILS)
        srcs.append({
            'author': author,
            'title': title,
            'year': year,
            'format': fmt,
            'level': lvl,
            'availability': av,
            '_fc': pick(rs, 'fc' + str(j), FORMAT_CUES[fmt]),
            '_lc': pick(rs, 'lc' + str(j), LEVEL_CUES[lvl]),
            '_ac': pick(rs, 'vc' + str(j), AVAIL_CUES[av]),
        })
    facts = {
        'course_code': course,
        'min_year': miny,
        'max_entries': maxe,
        'sources': [
            {
                'author': s['author'],
                'title': s['title'],
                'year': s['year'],
                'format': s['format'],
                'level': s['level'],
                'availability': s['availability'],
            }
            for s in srcs
        ],
    }
    tmpl = i % len(RENDERERS)
    text = RENDERERS[tmpl](course, miny, maxe, srcs, rs)
    _id = 'v-s0656-' + ('%02d' % i)
    return _id, text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, required=True)
    args = ap.parse_args()
    n = args.per_task
    rows = []
    for i in range(n):
        _id, text, facts = build_row(args.seed, i)
        rows.append({'id': _id, 'sample_no': 656, 'input': text, 'facts': facts})
    out = sys.stdout
    for row in rows:
        out.write(json.dumps(row))
        out.write('\n')


if __name__ == '__main__':
    main()
