import argparse
import hashlib
import json
import sys

COURSE_TITLES = [
    'Introduction to Comparative Urban Ecology',
    'Seminar in Modern Statistical Methods',
    'Survey of Coastal Geomorphology',
    'Advanced Topics in Public Health Ethics',
    'Foundations of Machine Translation',
    'Readings in Environmental Law',
    'Topics in Cognitive Neuroscience',
    'Methods for Archaeological Fieldwork',
    'Global Supply Chain Analytics',
    'Special Problems in Music Theory'
]

LEVELS = ['undergraduate', 'graduate']
LEVEL_CUES = {
    'undergraduate': ['undergraduate', 'upper-division', '100-level', '200-level'],
    'graduate': ['graduate', 'master', 'seminar']
}

KINDS = ['book', 'article', 'monograph']
KIND_CUES = {
    'book': ['book', 'volume'],
    'article': ['article', 'journal'],
    'monograph': ['monograph', 'study']
}

AUTHORS = [
    'Mara Voss', 'Ilya Ren', 'Tessa Noll', 'Owen Karr', 'Priya Sen',
    'Jonas Weir', 'Lena Farrow', 'Milo Hart', 'Nadia Quill', 'Ravi Soren',
    'Elin Marsh', 'Cato Vane'
]

TITLES = [
    'Sediment Flows in River Deltas',
    'Causal Inference for Field Studies',
    'Tidal Wetlands and Coastal Change',
    'Ethics of Population Health Data',
    'Alignment Models for Low-Resource Languages',
    'Regulatory Boundaries in Land Use',
    'Attention Networks in Visual Learning',
    'Survey Design for Buried Sites',
    'Inventory Risk under Demand Shocks',
    'Counterpoint and Harmonic Syntax',
    'Urban Heat and Green Infrastructure',
    'Sampling Frames for Rare Events'
]

def digest_for(seed, n):
    return hashlib.sha256((seed + '-' + str(n)).encode()).digest()

def pick(seq, d, i):
    return seq[d[i % len(d)] % len(seq)]

def make_sources(n, d):
    count = 3 + (d[2] % 3)
    sources = []
    for j in range(count):
        author = AUTHORS[(d[3 + j] + j) % len(AUTHORS)]
        title = TITLES[(d[4 + j] + 2 * j) % len(TITLES)]
        year = 1998 + (d[5 + j] % 30)
        kind = KINDS[(n + j + d[6 + j]) % len(KINDS)]
        sources.append({'author': author, 'title': title, 'year': year, 'kind': kind})
    return sources

def source_block(sources, n, d):
    lines = []
    for j, s in enumerate(sources):
        kind_cue = KIND_CUES[s['kind']][d[(7 + j) % len(d)] % len(KIND_CUES[s['kind']])]
        fmt = (n + j) % 5
        if fmt == 0:
            lines.append(str(j + 1) + '. ' + s['author'] + '. ' + s['title'] + '. ' + str(s['year']) + '. ' + kind_cue + '.')
        elif fmt == 1:
            lines.append(s['author'] + ' | ' + s['title'] + ' | ' + str(s['year']) + ' | ' + kind_cue)
        elif fmt == 2:
            lines.append(s['title'] + ' — ' + s['author'] + ', ' + str(s['year']) + ', ' + kind_cue)
        elif fmt == 3:
            lines.append(kind_cue + ' ' + str(j + 1) + ': ' + s['author'] + ', ' + s['title'] + ' (' + str(s['year']) + ')')
        else:
            lines.append(str(s['year']) + ' ' + kind_cue + ': ' + s['author'] + '. ' + s['title'] + '.')
    return '\n'.join(lines)

def make_input(n, seed, d, course_title, level, sources):
    ref = d.hex()[:10].upper()
    level_cue = LEVEL_CUES[level][d[11] % len(LEVEL_CUES[level])]
    block = source_block(sources, n, d)
    t = n % 10
    if t == 0:
        return 'CURRICULUM OFFICE — OUTSIDE READING PACKET\nRef ' + ref + '\nTo: Library Acquisitions\nFrom: Curriculum Office\nRe: Outside reading assignment for ' + course_title + '\nCourse level: ' + level_cue + '\nThe instructor requests a bibliography of specialized materials for the outside reading assignment. Candidate items from the library list follow.\n\nCandidate list\n' + block
    if t == 1:
        return 'SYLLABUS APPENDIX — ' + course_title + '\nDocument ' + ref + '\nLevel designation: ' + level_cue + '\nOutside reading assignment: compile specialized materials.\nLibrary list (candidate sources)\n' + block
    if t == 2:
        return 'DEPARTMENT READING PACKET COVER SHEET\nPacket ' + ref + '\nCourse: ' + course_title + '\nLevel: ' + level_cue + '\nAttached: acquisitions slip for outside reading assignment.\n' + block
    if t == 3:
        return 'EMAIL — LIBRARY LIAISON\nMessage ' + ref + '\nSubject: Outside reading bibliography — ' + course_title + '\nInstructor note: This is a ' + level_cue + ' course. Please compile specialized materials from the candidate list below.\n' + block
    if t == 4:
        return 'COURSE PROPOSAL FORM\nForm ' + ref + '\nProposed course title: ' + course_title + '\nLevel: ' + level_cue + '\nOutside reading assignment needs a bibliography of specialized materials. Candidate library holdings:\n' + block
    if t == 5:
        return 'LIBRARY CANDIDATE LIST — ANNOTATED\nList ' + ref + '\nFor course ' + course_title + ' (' + level_cue + ')\nPurpose: outside reading assignment bibliography.\n' + block
    if t == 6:
        return 'READING ASSIGNMENT REQUEST\nRequest ' + ref + '\nCourse title: ' + course_title + '\nLevel: ' + level_cue + '\nPlease prepare a bibliography of specialized materials for outside reading. Candidate sources:\n' + block
    if t == 7:
        return 'CURRICULUM COMMITTEE PACKET\nItem ' + ref + '\nCourse: ' + course_title + '\nLevel: ' + level_cue + '\nAction requested: compile bibliography for outside reading assignment.\nLibrary list:\n' + block
    if t == 8:
        return 'INSTRUCTOR BIBLIOGRAPHY REQUEST\nRef ' + ref + '\nCourse: ' + course_title + '\nLevel: ' + level_cue + '\nI need specialized materials for the outside reading assignment. The library sent these candidates:\n' + block
    return 'COURSE PACKET — READING LIST WORKSHEET\nWorksheet ' + ref + '\nTitle: ' + course_title + '\nLevel: ' + level_cue + '\nTask: compile bibliography of specialized materials for outside reading.\nCandidate sources\n' + block

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    n_rows = args.per_task
    for n in range(n_rows):
        d = digest_for(args.seed, n)
        course_title = COURSE_TITLES[d[0] % len(COURSE_TITLES)]
        level = LEVELS[(n + d[1]) % len(LEVELS)]
        sources = make_sources(n, d)
        input_text = make_input(n, args.seed, d, course_title, level, sources)
        facts = {'course': {'title': course_title, 'level': level}, 'sources': sources}
        row = {'id': 'v-626-' + str(n).zfill(2), 'sample_no': 626, 'input': input_text, 'facts': facts}
        print(json.dumps(row, ensure_ascii=False, separators=(',', ':')))

if __name__ == '__main__':
    main()
