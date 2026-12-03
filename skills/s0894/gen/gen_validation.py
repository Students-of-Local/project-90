#!/usr/bin/env python3
# Blind validation cases for family s0894, sample 894.
import argparse
import hashlib
import json
import sys

NL = chr(10)

PREFIXES = (
    'FW',
    'IR',
    'VAL',
    'CI',
    'SR',
    'NOTE',
    'PKG',
    'LOG',
    'BRF',
    'SUM',
)

CLAIM_SETS = (
    ('C3', 'C4'),
    ('K1', 'K2'),
    ('A7', 'B7', 'D7'),
    ('N4', 'N5'),
    ('P1', 'P2', 'P3', 'P4'),
    ('G8',),
    ('M1', 'M2', 'M3'),
    ('Q1', 'Q2'),
    ('W3', 'E3'),
    ('S1', 'S2', 'S3'),
)

PLACES = (
    'Cedar Junction',
    'Millford Yard',
    'Harbor Annex',
    'North Platform',
    'Quarry Gate',
    'West Siding',
    'Lake Transfer',
    'Orchard Depot',
    'Maple Lot',
    'Iron Bridge',
)

DESKS = (
    'Night Watch',
    'Port Desk',
    'Rail Desk',
    'Venue Desk',
    'Route Desk',
    'Warehouse Desk',
    'Perimeter Desk',
    'Manifest Desk',
    'Camera Desk',
    'Liaison Desk',
)

POINTS = (
    'a box truck used the quarry entrance after dark',
    'vendors staged pallets before the load-in',
    'the side door stayed propped open during the delivery window',
    'credential scanning failed during the inbound rush',
    'a radio check used the retired call sign',
    'the north camera was covered for part of the evening',
    'pallets left the dock without a matching manifest line',
    'a visitor remained in the service hall after closing',
    'the gate log skipped an outbound vehicle',
    'a contractor badge was shared at the turnstile',
    'freight sat on the siding past the scheduled pull',
    'the alarm panel was silenced and then reset',
)

POOL = (
    'liaison note',
    'patrol debrief',
    'open-source rollup',
    'toll summary',
    'venue log',
    'carrier interview',
    'neighbor statement',
    'camera index',
    'badge report',
    'ramp interview',
)

TAGS = (
    'amber',
    'birch',
    'cobalt',
    'dune',
    'ember',
    'flint',
    'grove',
    'hazel',
    'ivory',
    'juniper',
    'kelp',
    'lark',
    'moss',
    'nectar',
    'oak',
    'pebble',
    'quartz',
    'reed',
    'sage',
    'thistle',
    'upland',
    'violet',
    'willow',
    'yarrow',
)


def draw_int(seed, n, lo, hi):
    digest = hashlib.sha256(f"{seed}-{n}".encode()).digest()
    span = hi - lo + 1
    return lo + int.from_bytes(digest, 'big') % span


class Deck:
    def __init__(self, seed):
        self.seed = seed
        self.n = 0

    def pick(self, lo, hi):
        value = draw_int(self.seed, self.n, lo, hi)
        self.n += 1
        return value


def fail(msg):
    sys.stderr.write(msg + NL)
    sys.exit(1)


def lines_to_text(lines):
    return NL.join(lines) + NL


def show(names, sep=', '):
    if not names:
        return 'none'
    return sep.join(names)


def take_sources(draw, k):
    pool = list(POOL)
    if k > len(pool):
        fail('source pool short')
    chosen = []
    for _ in range(k):
        idx = draw.pick(0, len(pool) - 1)
        chosen.append(pool.pop(idx))
    return chosen


def tag_line(index):
    n = len(TAGS)
    a = TAGS[index % n]
    b = TAGS[(index // n + 5) % n]
    c = TAGS[(index // (n * n) + 11) % n]
    return f'Administrative file tag {a} {b} {c} is not a claim.'


def close(lines, index):
    lines.append(tag_line(index))
    return lines_to_text(lines)


def counts_for(kind, draw, k):
    out = []
    for j in range(k):
        if kind == 0:
            out.append((draw.pick(1, 8), 0))
        elif kind == 1:
            out.append((0, draw.pick(1, 8)))
        elif kind == 2:
            out.append((draw.pick(1, 6), draw.pick(1, 6)))
        elif kind == 3:
            if j == 0:
                out.append((0, 0))
            else:
                out.append((draw.pick(1, 5), draw.pick(1, 5)))
        elif kind == 4:
            if j % 2 == 0:
                out.append((draw.pick(1, 7), 0))
            else:
                out.append((0, draw.pick(1, 7)))
        elif kind == 5:
            out.append((draw.pick(4, 9), draw.pick(4, 9)))
        elif kind == 6:
            out.append((draw.pick(3, 9), draw.pick(0, 1)))
        elif kind == 7:
            out.append((draw.pick(0, 1), draw.pick(3, 9)))
        elif kind == 8:
            both = draw.pick(1, 6)
            out.append((both, both))
        elif kind == 9:
            if j == 0:
                out.append((draw.pick(2, 8), 0))
            elif j == 1:
                out.append((0, draw.pick(2, 8)))
            else:
                out.append((draw.pick(1, 4), draw.pick(1, 4)))
        else:
            fail('kind')
    return out


def report_id_for(draw, kind, used):
    prefix = PREFIXES[kind]
    for _ in range(40):
        rid = prefix + '-' + str(draw.pick(1000, 9999))
        if rid not in used:
            used.add(rid)
            return rid
    fail('report id collision')


def flavor(draw, k):
    place = PLACES[draw.pick(0, len(PLACES) - 1)]
    desk = DESKS[draw.pick(0, len(DESKS) - 1)]
    points = []
    for _ in range(k):
        points.append(POINTS[draw.pick(0, len(POINTS) - 1)])
    return place, desk, points


def prep(draw, index, used):
    kind = index % 10
    cids = CLAIM_SETS[kind]
    counts = counts_for(kind, draw, len(cids))
    rid = report_id_for(draw, kind, used)
    place, desk, points = flavor(draw, len(cids))
    bundles = []
    for cid, count, point in zip(cids, counts, points):
        corr, contra = count
        bundles.append((
            cid,
            point,
            corr,
            contra,
            take_sources(draw, corr),
            take_sources(draw, contra),
        ))
    return rid, place, desk, bundles


def render(kind, index, rid, place, desk, bundles):
    if kind == 0:
        lines = [
            'COUNTY FUSION WATCH',
            'All-source validation worksheet',
            f'Desk: {desk}',
            f'Place: {place}',
            f'Report identifier: {rid}',
            'Purpose: validate known intelligence in the report with data from other sources.',
            'The original report is not an other source.',
            '',
        ]
        for cid, point, corr, contra, corr_list, contra_list in bundles:
            lines.extend([
                f'Known claim {cid}',
                f'Known intelligence already on file: {point}.',
                f'Corroborating other sources: {corr} ({show(corr_list)}).',
                f'Contradicting other sources: {contra} ({show(contra_list)}).',
                '',
            ])
        lines.append(f'Disposition: file this validation with {rid}.')
        return close(lines, index)
    if kind == 1:
        lines = [
            'SOURCE COMPARISON REGISTER',
            f'Package {rid}',
            f'Office: {desk}',
            f'Site: {place}',
            'This register validates known intelligence against data from other sources.',
            'Read each claim row from left to right as claim, contradicting other sources, corroborating other sources, then the known point.',
            'Contradicting other sources contradict the known intelligence.',
            'Corroborating other sources corroborate the known intelligence.',
            'Claim | Contradicting other sources | Corroborating other sources | Known point',
        ]
        for cid, point, corr, contra, corr_list, contra_list in bundles:
            lines.append(
                f'{cid} | {contra} ({show(contra_list, "; ")}) | {corr} ({show(corr_list, "; ")}) | {point}'
            )
        lines.append('End of register. Original reporting is excluded from the other-source columns.')
        return close(lines, index)
    if kind == 2:
        letters = ('A', 'B', 'C', 'D', 'E')
        lines = [
            'FM NIGHT WATCH',
            'TO FILE',
            f'INFO {desk}',
            f'SUBJ validation of known intelligence {rid}',
            f'LOC {place}',
            'This cable validates known intelligence using data from other sources.',
            'Figures below count other sources only.',
        ]
        for n, bundle in enumerate(bundles):
            cid, point, corr, contra, corr_list, contra_list = bundle
            lines.append(
                f'Item {letters[n]}. The known reporting says {point}. '
                f'Other-source check found {contra} contradicting ({show(contra_list)}) '
                f'and {corr} corroborating ({show(corr_list)}). Claim {cid}.'
            )
        lines.append(f'File the cable under {rid}.')
        return close(lines, index)
    if kind == 3:
        lines = [
            f'From: {desk}',
            'To: Validation queue',
            f'Subject: other-source check for {rid}',
            f'Site note: {place}',
            'Please validate the known intelligence using the data from other sources listed here.',
            'Do not add the original report into the outside totals.',
        ]
        for cid, point, corr, contra, corr_list, contra_list in bundles:
            corr_word = 'source' if corr == 1 else 'sources'
            contra_word = 'source' if contra == 1 else 'sources'
            lines.extend([
                f'Claim {cid}',
                f'Held as known intelligence: {point}.',
                f'Outside corroborating set, {corr} {corr_word}: {show(corr_list, "; ")}.',
                f'Outside contradicting set, {contra} {contra_word}: {show(contra_list, "; ")}.',
                '',
            ])
        lines.append('End of message.')
        return close(lines, index)
    if kind == 4:
        lines = [
            'VALIDATION FORM',
            f'Report box: {rid}',
            f'Unit: {desk}',
            f'Location: {place}',
            'Form purpose: validate known intelligence with data from other sources.',
            'Enter other-source results under each known item. Leave the claim label in the last line of the block.',
        ]
        for cid, point, corr, contra, corr_list, contra_list in bundles:
            lines.extend([
                f'Known item: {point}.',
                f'Corroborating other sources {corr}: {show(corr_list)}.',
                f'Contradicting other sources {contra}: {show(contra_list)}.',
                f'Claim label {cid}',
                '',
            ])
        lines.append('Form complete.')
        return close(lines, index)
    if kind == 5:
        lines = [
            'AFTER ACTION SOURCE CHECK',
            f'Brief {rid}',
            f'{desk} / {place}',
            'This check validates known intelligence by laying data from other sources beside it.',
            'The standing brief is the known side. The logs that follow are other sources.',
        ]
        for cid, point, corr, contra, corr_list, contra_list in bundles:
            lines.extend([
                f'The standing report is that {point}.',
                f'Claim {cid} is the known claim.',
                f'Logged corroborating other sources: {corr}. Names: {show(corr_list)}.',
                f'Logged contradicting other sources: {contra}. Names: {show(contra_list)}.',
            ])
        lines.append('After action check closed.')
        return close(lines, index)
    if kind == 6:
        lines = [
            'DISSEMINATION ANNEX',
            f'Reference {rid}',
            f'Prepared by {desk} for {place}',
            'Annex purpose is to validate known intelligence with data from other sources.',
            'Each block gives the known point, then the corroborating total, then the contradicting total.',
        ]
        for cid, point, corr, contra, corr_list, contra_list in bundles:
            lines.extend([
                f'Prior intelligence {cid}: {point}.',
                f'Corroborating other-source total {corr}',
                f'Corroborating names: {show(corr_list, " / ")}',
                f'Contradicting other-source total {contra}',
                f'Contradicting names: {show(contra_list, " / ")}',
                '',
            ])
        lines.append('Annex ends. Totals exclude the reference itself.')
        return close(lines, index)
    if kind == 7:
        lines = [
            'RECORDS CHECK NOTE',
            f'File {rid}',
            f'Desk {desk}',
            f'Place {place}',
            'Records purpose: validate known intelligence against data from other sources.',
            'The against-count is contradicting other sources and is written before the for-count.',
            'The for-count is corroborating other sources.',
        ]
        for cid, point, corr, contra, corr_list, contra_list in bundles:
            lines.extend([
                f'What is already known ({cid}): {point}.',
                f'Sources contradicting it: {contra} ({show(contra_list)}).',
                f'Sources corroborating it: {corr} ({show(corr_list)}).',
            ])
        lines.append('Note filed.')
        return close(lines, index)
    if kind == 8:
        lines = [
            'DUTY BRIEFING CARD',
            f'Card {rid}',
            f'{desk}, {place}',
            'Brief the validation of known intelligence using data from other sources.',
            'Listen for the contradicting figure before the corroborating figure.',
        ]
        for cid, point, corr, contra, corr_list, contra_list in bundles:
            lines.extend([
                f'Known claim text: {point}.',
                f'For {cid}, {contra} other sources are contradicting ({show(contra_list)}) and {corr} other sources are corroborating ({show(corr_list)}).',
            ])
        lines.append('Card complete.')
        return close(lines, index)
    if kind == 9:
        lines = [
            'SHIFT VALIDATION LOG',
            f'Log {rid}',
            f'Post: {desk}',
            f'Ground: {place}',
            'Shift task: validate known intelligence with data from other sources.',
            'Answer the contradicting question before the corroborating question.',
        ]
        for cid, point, corr, contra, corr_list, contra_list in bundles:
            lines.extend([
                f'On the books for {cid}: {point}.',
                f'How many other sources are contradicting? {contra}',
                f'Contradicting names: {show(contra_list)}',
                f'How many other sources are corroborating? {corr}',
                f'Corroborating names: {show(corr_list)}',
                '',
            ])
        lines.append('Log signed by the watch.')
        return close(lines, index)
    fail('render kind')


def make_id(index):
    if index < 100:
        body = 't894-' + f'{index:02d}'
    else:
        body = 't894-' + str(index)
    ident = 'v-' + body
    if not valid_id(ident):
        fail('bad id')
    return ident


def make_row(index, rid, bundles, text):
    claims = []
    for cid, point, corr, contra, corr_list, contra_list in bundles:
        if len(corr_list) != corr or len(contra_list) != contra:
            fail('list length')
        claims.append({
            'claim_id': cid,
            'corroborating_sources': corr,
            'contradicting_sources': contra,
        })
    return {
        'id': make_id(index),
        'sample_no': 894,
        'input': text,
        'facts': {
            'report_id': rid,
            'claims': claims,
        },
    }


def build_rows(seed, per_task):
    deck = Deck(seed)
    used = set()
    rows = []
    for index in range(per_task):
        kind = index % 10
        rid, place, desk, bundles = prep(deck, index, used)
        text = render(kind, index, rid, place, desk, bundles)
        rows.append(make_row(index, rid, bundles, text))
    return rows


def valid_id(value):
    if not isinstance(value, str) or not value.startswith('v-'):
        return False
    body = value[2:]
    if not 1 <= len(body) <= 40:
        return False
    for ch in body:
        if not (ch.isalnum() or ch == '-'):
            return False
    return True


def whole_word(text, phrase):
    if not isinstance(phrase, str) or phrase.strip() == '':
        return False
    start = 0
    while True:
        j = text.find(phrase, start)
        if j < 0:
            return False
        left_ok = j == 0 or not text[j - 1].isalnum()
        end = j + len(phrase)
        right_ok = end == len(text) or not text[end].isalnum()
        if left_ok and right_ok:
            return True
        start = j + 1


def standalone_numbers(text):
    found = []
    i = 0
    n = len(text)
    while i < n:
        if text[i].isdigit():
            j = i
            while j < n and text[j].isdigit():
                j += 1
            found.append(int(text[i:j]))
            i = j
        else:
            i += 1
    return found


def fold(text):
    return ' '.join(text.lower().split())


def wording_key(text):
    parts = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isdigit():
            while i < n and text[i].isdigit():
                i += 1
            parts.append('0')
        elif ch.isspace():
            while i < n and text[i].isspace():
                i += 1
            parts.append(' ')
        else:
            parts.append(ch)
            i += 1
    return ''.join(parts).strip()


def has_expected(obj):
    if isinstance(obj, dict):
        if 'expected' in obj:
            return True
        return any(has_expected(value) for value in obj.values())
    if isinstance(obj, list):
        return any(has_expected(value) for value in obj)
    return False


def facts_ok(facts):
    if not isinstance(facts, dict) or set(facts) != {'report_id', 'claims'}:
        return False
    rid = facts['report_id']
    claims = facts['claims']
    if not isinstance(rid, str) or rid.strip() == '' or rid != rid.strip():
        return False
    if not isinstance(claims, list) or len(claims) == 0:
        return False
    seen = set()
    for claim in claims:
        if not isinstance(claim, dict):
            return False
        if set(claim) != {'claim_id', 'corroborating_sources', 'contradicting_sources'}:
            return False
        cid = claim['claim_id']
        if not isinstance(cid, str) or cid.strip() == '' or cid != cid.strip():
            return False
        if cid in seen or cid in rid or rid in cid:
            return False
        for other in seen:
            if cid in other or other in cid:
                return False
        seen.add(cid)
        for key in ('corroborating_sources', 'contradicting_sources'):
            value = claim[key]
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                return False
    return True


def strings_and_numbers_ok(text, facts):
    rid = facts['report_id']
    if not whole_word(text, rid):
        return False
    masked = text.replace(rid, ' ')
    for claim in facts['claims']:
        cid = claim['claim_id']
        if not whole_word(text, cid) or not whole_word(masked, cid):
            return False
    ordered = sorted(facts['claims'], key=lambda item: len(item['claim_id']), reverse=True)
    for claim in ordered:
        masked = masked.replace(claim['claim_id'], ' ')
    found = standalone_numbers(masked)
    needed = []
    for claim in facts['claims']:
        needed.append(claim['corroborating_sources'])
        needed.append(claim['contradicting_sources'])
    for value in needed:
        if value not in found:
            return False
    for value in found:
        if value not in needed:
            return False
    return True


def check_rows(rows, per_task):
    if len(rows) != per_task:
        fail('row count')
    seen_ids = set()
    seen_fold = set()
    by_sample = {}
    for row in rows:
        if set(row) != {'id', 'sample_no', 'input', 'facts'}:
            fail('row keys')
        if has_expected(row):
            fail('expected')
        if row['sample_no'] != 894 or isinstance(row['sample_no'], bool):
            fail('sample')
        if row['id'] in seen_ids or not valid_id(row['id']):
            fail('id')
        seen_ids.add(row['id'])
        if not isinstance(row['input'], str) or row['input'].strip() == '':
            fail('input')
        folded = fold(row['input'])
        if folded in seen_fold:
            fail('duplicate input')
        seen_fold.add(folded)
        if not facts_ok(row['facts']) or not strings_and_numbers_ok(row['input'], row['facts']):
            fail('facts ' + row['id'])
        by_sample.setdefault(row['sample_no'], []).append(row['input'])
    if per_task == 0:
        return
    if set(by_sample) != {894}:
        fail('sample set')
    texts = by_sample[894]
    if len(texts) != per_task:
        fail('per sample')
    counts = {}
    for text in texts:
        key = wording_key(text)
        counts[key] = counts.get(key, 0) + 1
    half = len(texts) / 2
    for count in counts.values():
        if count > half:
            fail('wording')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seed', required=True)
    parser.add_argument('--per-task', type=int, required=True, dest='per_task')
    args = parser.parse_args()
    if args.per_task < 0:
        fail('per-task must be >= 0')
    rows = build_rows(args.seed, args.per_task)
    check_rows(rows, args.per_task)
    for row in rows:
        sys.stdout.write(json.dumps(row, ensure_ascii=True) + NL)


if __name__ == '__main__':
    main()
