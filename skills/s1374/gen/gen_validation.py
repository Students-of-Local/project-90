#!/usr/bin/env python3
import argparse
import hashlib
import json
import sys

JOBS = [
    'Harborline Supply Co Spring Flyer',
    'Quillon Garden Club Newsletter',
    'Marrow and Pike Bindery Price List',
    'Tessaly Fabrication Safety Notice',
    'Northgate Provisions Weekly Circular',
    'Ostrow Tool Works Service Schedule',
    'Perrin and Lyle Stationers Catalog',
    'Dunmore Cold Storage Delivery Log',
    'Selkirk Mill Supply Trade Sheet',
    'Arbor and Fen Print Open House',
    'Carrow Boatyard Winter Hours',
    'Linden Row Bakery Menu Card',
]

TEXTS = [
    'Spring Clearance Sale',
    'Dock lines, cleats and bumpers',
    'Sale ends Sunday at all Harborline stores',
    'Free delivery on orders over 200 dollars',
    'Open daily 8 to 6',
    'Autumn Bulb Swap',
    'Saturday 14 October at the Quillon Depot hall',
    'Bring labeled bulbs in paper bags',
    'Volunteers needed for the seed table',
    'New prices effective the first of the month',
    'Call the shop before you load the truck',
    'Safety glasses required past this point',
    'Fresh bread out of the oven at seven',
    'Ask about our trade account terms',
    'Parking is behind the building on Alder Street',
    'Winter hours start the second week of November',
]

NAMES = ['R. Calder', 'M. Osei', 'T. Vance', 'L. Brandt', 'S. Iyer', 'D. Kowal', 'P. Nkemelu', 'J. Ferro']

NEW_CUES = ['NEW PAGE', 'starts a new page', 'page break before']
FLOW_CUES = ['FLOW', 'follows previous', 'same page if it fits']


def h(seed, n, k):
    return hashlib.sha256(('%s-%s-%s' % (seed, n, k)).encode('utf-8')).digest()


def pick(seed, n, k, seq):
    return seq[int.from_bytes(h(seed, n, k)[:4], 'big') % len(seq)]


def ri(seed, n, k, lo, hi):
    return lo + int.from_bytes(h(seed, n, k)[:8], 'big') % (hi - lo + 1)


def cue(seed, n, i, st):
    arr = NEW_CUES if st == 'new_page' else FLOW_CUES
    return arr[int.from_bytes(h(seed, n, 'cue%d' % i)[:4], 'big') % len(arr)]


def build(seed, n):
    f = {}
    f['job_name'] = pick(seed, n, 'job', JOBS)
    f['page_width_pt'] = pick(seed, n, 'pw', [612, 595, 540, 504, 648, 720, 522])
    f['page_height_pt'] = pick(seed, n, 'ph', [792, 842, 612, 1008, 540, 720])
    f['margin_top_pt'] = ri(seed, n, 'mt', 24, 72)
    f['margin_bottom_pt'] = ri(seed, n, 'mb', 24, 72)
    f['margin_left_pt'] = ri(seed, n, 'ml', 18, 60)
    f['margin_right_pt'] = ri(seed, n, 'mr', 18, 60)
    f['char_width_pct'] = pick(seed, n, 'cw', [45, 50, 55, 60, 42, 48])
    f['leading_add_pt'] = ri(seed, n, 'la', 2, 8)
    f['gap_pt'] = ri(seed, n, 'gp', 4, 18)
    f['min_size_pt'] = pick(seed, n, 'mn', [9, 10, 11, 12, 14, 16])
    nb = ri(seed, n, 'nb', 3, 9)
    start_i = ri(seed, n, 'ti', 0, len(TEXTS) - 1)
    blocks = []
    for i in range(nb):
        text = TEXTS[(start_i + i) % len(TEXTS)]
        if i == nb - 1:
            st = 'new_page'
        elif i == 0:
            st = 'flow'
        else:
            st = 'new_page' if ri(seed, n, 'st%d' % i, 0, 4) == 0 else 'flow'
        blocks.append({
            'text': text,
            'chars': len(text),
            'requested_size_pt': pick(seed, n, 'sz%d' % i, [48, 36, 30, 24, 18, 14, 12, 10, 9]),
            'indent_pt': pick(seed, n, 'in%d' % i, [0, 0, 0, 12, 18, 24, 36]),
            'start': st,
        })
    f['blocks'] = blocks
    return f


def t1(f, seed, n):
    L = []
    L.append('PREPRESS JOB TICKET %d' % ri(seed, n, 'tk', 1000, 9999))
    L.append('Job title: %s' % f['job_name'])
    L.append('Trim size: %d x %d pt' % (f['page_width_pt'], f['page_height_pt']))
    L.append('Margins: top %d, bottom %d, left %d, right %d pt' % (f['margin_top_pt'], f['margin_bottom_pt'], f['margin_left_pt'], f['margin_right_pt']))
    L.append('Type rules: average character width %d%% of the point size, leading add %d pt, gap between blocks %d pt, smallest allowed size %d pt' % (f['char_width_pct'], f['leading_add_pt'], f['gap_pt'], f['min_size_pt']))
    L.append('')
    L.append('COPY-FIT SHEET (sheet order)')
    L.append('Text | Chars | Size | Indent | Start')
    for i, b in enumerate(f['blocks']):
        L.append('%s | %d | %d | %d | %s' % (b['text'], b['chars'], b['requested_size_pt'], b['indent_pt'], cue(seed, n, i, b['start'])))
    return '\n'.join(L)


def t2(f, seed, n):
    L = []
    L.append('COPY-FIT WORKSHEET - %s' % f['job_name'])
    L.append('Trim: %d wide, %d high (points)' % (f['page_width_pt'], f['page_height_pt']))
    L.append('Margins: %d top, %d bottom, %d left, %d right' % (f['margin_top_pt'], f['margin_bottom_pt'], f['margin_left_pt'], f['margin_right_pt']))
    L.append('Type: characters average %d percent of the set size; leading = size + %d; %d points between blocks; floor %d' % (f['char_width_pct'], f['leading_add_pt'], f['gap_pt'], f['min_size_pt']))
    L.append('')
    L.append('Start | Text | Chars | Requested | Indent')
    for i, b in enumerate(f['blocks']):
        L.append('%s | %s | %d | %d | %d' % (cue(seed, n, i, b['start']), b['text'], b['chars'], b['requested_size_pt'], b['indent_pt']))
    return '\n'.join(L)


def t3(f, seed, n):
    L = []
    L.append('MEMORANDUM')
    L.append('To: Prepress room')
    L.append('From: %s, production coordinator' % pick(seed, n, 'nm', NAMES))
    L.append('Re: %s' % f['job_name'])
    L.append('')
    L.append('Make up the job on a %d by %d point trim. Hold %d points at the top, %d at the bottom, %d at the left and %d at the right.' % (f['page_width_pt'], f['page_height_pt'], f['margin_top_pt'], f['margin_bottom_pt'], f['margin_left_pt'], f['margin_right_pt']))
    L.append('Characters run about %d%% of the point size. One line height is the size plus %d points, and leave %d points between one block and the next.' % (f['char_width_pct'], f['leading_add_pt'], f['gap_pt']))
    L.append('Nothing goes below %d points.' % f['min_size_pt'])
    L.append('')
    L.append('Block schedule, in sheet order:')
    for i, b in enumerate(f['blocks']):
        L.append('%d. %s - %d characters, requested %d pt, indent %d pt, %s' % (i + 1, b['text'], b['chars'], b['requested_size_pt'], b['indent_pt'], cue(seed, n, i, b['start'])))
    return '\n'.join(L)


def t4(f, seed, n):
    L = []
    L.append('+-------------------------------------------+')
    L.append('| COPY-FIT SHEET   %s' % f['job_name'])
    L.append('+-------------------------------------------+')
    L.append('Trim %d x %d pt. Margins t %d b %d l %d r %d.' % (f['page_width_pt'], f['page_height_pt'], f['margin_top_pt'], f['margin_bottom_pt'], f['margin_left_pt'], f['margin_right_pt']))
    L.append('Chars %d%% of size. Leading add %d. Gap %d. Min %d.' % (f['char_width_pct'], f['leading_add_pt'], f['gap_pt'], f['min_size_pt']))
    L.append('')
    L.append('| Text | Chars | Size | Ind | Start |')
    for i, b in enumerate(f['blocks']):
        L.append('| %s | %d | %d | %d | %s |' % (b['text'], b['chars'], b['requested_size_pt'], b['indent_pt'], cue(seed, n, i, b['start'])))
    return '\n'.join(L)


def t5(f, seed, n):
    L = []
    L.append('From: %s' % pick(seed, n, 'nm', NAMES))
    L.append('To: prepress')
    L.append('Subject: %s - copy fit' % f['job_name'])
    L.append('')
    L.append('Attached is the sheet for %s. Trim is %d by %d points.' % (f['job_name'], f['page_width_pt'], f['page_height_pt']))
    L.append('Margins are %d top, %d bottom, %d left, %d right.' % (f['margin_top_pt'], f['margin_bottom_pt'], f['margin_left_pt'], f['margin_right_pt']))
    L.append('Average character width is %d%% of the point size.' % f['char_width_pct'])
    L.append('Add %d points for leading, leave %d points between blocks, and do not go under %d points.' % (f['leading_add_pt'], f['gap_pt'], f['min_size_pt']))
    L.append('')
    for i, b in enumerate(f['blocks']):
        L.append('%s / %d chars / %d pt / indent %d / %s' % (b['text'], b['chars'], b['requested_size_pt'], b['indent_pt'], cue(seed, n, i, b['start'])))
    return '\n'.join(L)


def t6(f, seed, n):
    L = []
    L.append('JOB: %s' % f['job_name'])
    L.append('SECTION A - PAGE SETUP')
    L.append('trim width %d pt' % f['page_width_pt'])
    L.append('trim height %d pt' % f['page_height_pt'])
    L.append('margin top %d pt' % f['margin_top_pt'])
    L.append('margin bottom %d pt' % f['margin_bottom_pt'])
    L.append('margin left %d pt' % f['margin_left_pt'])
    L.append('margin right %d pt' % f['margin_right_pt'])
    L.append('character width %d percent' % f['char_width_pct'])
    L.append('leading add %d pt' % f['leading_add_pt'])
    L.append('gap %d pt' % f['gap_pt'])
    L.append('minimum size %d pt' % f['min_size_pt'])
    L.append('SECTION B - BLOCKS')
    for i, b in enumerate(f['blocks']):
        L.append('%s :: chars %d :: requested %d :: indent %d :: %s' % (b['text'], b['chars'], b['requested_size_pt'], b['indent_pt'], cue(seed, n, i, b['start'])))
    return '\n'.join(L)


def t7(f, seed, n):
    L = []
    L.append('PREPRESS CHECKLIST')
    L.append('Job: %s' % f['job_name'])
    L.append('[ ] trim %d x %d' % (f['page_width_pt'], f['page_height_pt']))
    L.append('[ ] margins top %d bottom %d left %d right %d' % (f['margin_top_pt'], f['margin_bottom_pt'], f['margin_left_pt'], f['margin_right_pt']))
    L.append('[ ] char width %d%%' % f['char_width_pct'])
    L.append('[ ] leading +%d' % f['leading_add_pt'])
    L.append('[ ] gap %d' % f['gap_pt'])
    L.append('[ ] min size %d' % f['min_size_pt'])
    L.append('Blocks:')
    for i, b in enumerate(f['blocks']):
        L.append('- %s (%d chars, %d pt, indent %d, %s)' % (b['text'], b['chars'], b['requested_size_pt'], b['indent_pt'], cue(seed, n, i, b['start'])))
    return '\n'.join(L)


def t8(f, seed, n):
    L = []
    L.append('JOB BAG COVER SHEET')
    L.append('Client job: %s' % f['job_name'])
    L.append('Stock/trim: %d x %d pt' % (f['page_width_pt'], f['page_height_pt']))
    L.append('Margins: head %d, foot %d, back %d, face %d' % (f['margin_top_pt'], f['margin_bottom_pt'], f['margin_left_pt'], f['margin_right_pt']))
    L.append('Type notes: avg char %d%% of size; leading size +%d; inter-block %d; min %d' % (f['char_width_pct'], f['leading_add_pt'], f['gap_pt'], f['min_size_pt']))
    L.append('')
    L.append('Copy blocks (top to bottom):')
    for i, b in enumerate(f['blocks']):
        L.append('%s - %d characters - set %d - indent %d - %s' % (b['text'], b['chars'], b['requested_size_pt'], b['indent_pt'], cue(seed, n, i, b['start'])))
    return '\n'.join(L)


def t9(f, seed, n):
    L = []
    L.append('WORK ORDER %d' % ri(seed, n, 'wo', 100, 999))
    L.append('Description: %s' % f['job_name'])
    L.append('Page %d x %d points; margins %d top, %d bottom, %d left, %d right.' % (f['page_width_pt'], f['page_height_pt'], f['margin_top_pt'], f['margin_bottom_pt'], f['margin_left_pt'], f['margin_right_pt']))
    L.append('Specification: character width %d percent, leading add %d points, block gap %d points, minimum point size %d.' % (f['char_width_pct'], f['leading_add_pt'], f['gap_pt'], f['min_size_pt']))
    L.append('')
    L.append('Block | Copy | Chars | Pt | Indent | Start')
    for i, b in enumerate(f['blocks']):
        L.append('%d | %s | %d | %d | %d | %s' % (i + 1, b['text'], b['chars'], b['requested_size_pt'], b['indent_pt'], cue(seed, n, i, b['start'])))
    return '\n'.join(L)


def t10(f, seed, n):
    L = []
    L.append('CLIENT SPECIFICATION')
    L.append('Job name: %s' % f['job_name'])
    L.append('The piece is %d points wide and %d points tall.' % (f['page_width_pt'], f['page_height_pt']))
    L.append('Please keep %d points top, %d bottom, %d left, %d right.' % (f['margin_top_pt'], f['margin_bottom_pt'], f['margin_left_pt'], f['margin_right_pt']))
    L.append('Our typeface averages %d%% character width. Leading should be size plus %d points. Space between blocks %d points. Minimum size %d points.' % (f['char_width_pct'], f['leading_add_pt'], f['gap_pt'], f['min_size_pt']))
    L.append('')
    L.append('Copy, in order:')
    for i, b in enumerate(f['blocks']):
        L.append('* %s - %d characters, %d point request, %d point indent, %s' % (b['text'], b['chars'], b['requested_size_pt'], b['indent_pt'], cue(seed, n, i, b['start'])))
    return '\n'.join(L)


TEMPLATES = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', required=True)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    rows = []
    for n in range(1, a.per_task + 1):
        f = build(a.seed, n)
        tpl = TEMPLATES[(n - 1) % len(TEMPLATES)]
        inp = tpl(f, a.seed, n)
        rows.append({'id': 'v-s1374-%02d' % n, 'sample_no': 1374, 'input': inp, 'facts': f})
    for r in rows:
        sys.stdout.write(json.dumps(r) + '\n')


if __name__ == '__main__':
    main()
