import argparse
import hashlib
import json
import string

SURNAMES = [
    'Okafor', 'Baptiste', 'Lindqvist', 'Haddad', 'Cole', 'Ibarra', 'Mensah', 'Varga',
    'Tanaka', 'Brennan', 'Castellano', 'Duarte', 'Eriksen', 'Fofana', 'Gustafsson',
    'Hollis', 'Iyer', 'Jovanovic', 'Kowalczyk', 'Larkin', 'Moreau', 'Nakamura',
    'Oyelaran', 'Petrov', 'Quinn', 'Rahman', 'Santoro', 'Thorsen', 'Umarov', 'Vasquez',
    'Whitfield', 'Yilmaz', 'Zielinski', 'Abernathy', 'Bianchi', 'Cardenas',
    'Delacroix', 'Engstrom', 'Farouk', 'Galvan',
]

SUBJ = {
    'SOC': ['Housing Debt', 'Eviction Courts', 'Neighborhood Wealth', 'Tenant Organizing',
            'Youth Mobility', 'Rental Markets', 'Community Trust', 'Migrant Households'],
    'PSY': ['Sleep Memory', 'Attention Training', 'Adolescent Stress', 'Peer Influence',
            'Decision Fatigue', 'Language Acquisition', 'Grief Response', 'Bilingual Cognition'],
    'ECON': ['Wage Bargaining', 'Credit Access', 'Trade Shocks', 'Household Savings',
             'Labor Mobility', 'Housing Supply', 'Minimum Pay', 'Market Concentration'],
    'HIST': ['Canal Labor', 'Port Cities', 'Harvest Records', 'Guild Archives',
             'Peasant Petitions', 'Maritime Trade', 'Textile Mills', 'Border Treaties'],
    'BIOL': ['Wetland Ecology', 'Pollinator Decline', 'Soil Microbes', 'Coral Recovery',
             'Seed Dispersal', 'River Fish', 'Forest Fungi', 'Urban Birds'],
    'POLS': ['Local Elections', 'Budget Politics', 'Voter Turnout', 'Coalition Bargaining',
             'Water Policy', 'Party Systems', 'Public Hearings', 'Land Reform'],
}
DEPTS = ['SOC', 'PSY', 'ECON', 'HIST', 'BIOL', 'POLS']
ASP = ['Patterns', 'Policy', 'Measurement', 'Networks', 'Inequality', 'Governance',
       'Change', 'Practice', 'Methods', 'Evidence']
PLACES = ['Mid-Sized Cities', 'Rural Districts', 'Coastal Regions', 'Postwar Europe',
          'Urban Schools', 'Border Towns', 'Highland Villages', 'Industrial Suburbs']

CUES = {
    'book': ['book', 'monograph', 'edited volume'],
    'journal_article': ['journal article', 'journal'],
    'report': ['report', 'white paper'],
    'website': ['website', 'web page', 'blog'],
    'introductory': ['introductory', 'beginner', 'general overview'],
    'specialized': ['specialized', 'advanced', 'research-level'],
    'in_library': ['in library', 'on shelf', 'available online'],
    'not_held': ['not held', 'not owned', 'no copy'],
}

YEAR_SENT = [
    'Use only sources published in {y} or later.',
    'Nothing published before {y} is acceptable.',
    'Earliest acceptable year: {y}.',
    'Sources from {y} onward only.',
]
MAX_SENT = [
    'Keep the list to no more than {m} readings.',
    'Reading limit: {m} entries.',
    'The maximum is {m} readings.',
    'Cap the list at {m} items.',
    'A ceiling of {m} readings applies.',
]


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.c = 0

    def int(self, k):
        d = hashlib.sha256(f"{self.seed}-{self.n}-{self.c}".encode()).digest()
        self.c += 1
        return int.from_bytes(d[:8], 'big') % k

    def pick(self, seq):
        return seq[self.int(len(seq))]

    def shuffle(self, seq):
        lst = list(seq)
        for i in range(len(lst) - 1, 0, -1):
            j = self.int(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def make_title(rng, dept, used):
    for _ in range(60):
        subj = rng.pick(SUBJ[dept])
        asp = rng.pick(ASP)
        pl = rng.pick(PLACES)
        p = rng.int(5)
        if p == 0:
            t = f"{subj} in {pl}"
        elif p == 1:
            t = f"{asp} of {subj}"
        elif p == 2:
            t = f"{subj}: {asp} and {rng.pick(ASP)}"
        elif p == 3:
            t = f"Rethinking {subj}"
        else:
            t = f"{subj} and {asp} in {pl}"
        if t not in used:
            used.add(t)
            return t
    t = f"{subj} Studies Volume {len(used) + 2}"
    used.add(t)
    return t


def make_authors(rng, m):
    names = rng.shuffle(SURNAMES)[:m]
    if rng.int(4) == 0:
        names[-1] = names[0]
    out = []
    for nm in names:
        while True:
            ini = rng.pick(string.ascii_uppercase) + '.'
            if rng.int(4) == 0:
                ini += ' ' + rng.pick(string.ascii_uppercase) + '.'
            a = f"{nm}, {ini}"
            if a not in out:
                out.append(a)
                break
    return out


def build(seed, i):
    rng = R(seed, i)
    dept = rng.pick(DEPTS)
    code = f"{dept} {100 + rng.int(400)}"
    min_year = 2005 + rng.int(12)
    m = 6 + rng.int(4)
    mode = rng.int(3)
    if mode == 0:
        k = 3 + rng.int(2)
        mx = k - 1
    elif mode == 1:
        k = 2 + rng.int(3)
        mx = k
    else:
        k = 2 + rng.int(3)
        mx = k + 1 + rng.int(2)
    cats = ['inc'] * k
    fails = ['level', 'format', 'year', 'unavail']
    off = rng.int(4)
    for j in range(m - k):
        cats.append(fails[(off + j) % 4])
    cats = rng.shuffle(cats)
    authors = make_authors(rng, m)
    used = set()
    boundary_inc = rng.int(3) > 0
    first_year_fail = True
    first_inc = True
    srcs = []
    nonweb = ['book', 'journal_article', 'report']
    for idx, cat in enumerate(cats):
        fmt = rng.pick(nonweb)
        level = 'specialized'
        av = 'in_library'
        year = min_year + rng.int(2025 - min_year)
        if cat == 'inc':
            if first_inc and boundary_inc:
                year = min_year
            first_inc = False
        elif cat == 'level':
            level = 'introductory'
        elif cat == 'format':
            fmt = 'website'
        elif cat == 'year':
            if first_year_fail:
                year = min_year - 1
                first_year_fail = False
            else:
                year = min_year - 1 - rng.int(10)
        elif cat == 'unavail':
            av = 'not_held'
        if cat in ('level', 'format', 'unavail') and rng.int(5) == 0:
            year = min_year - 1 - rng.int(8)
        srcs.append({
            'author': authors[idx],
            'title': make_title(rng, dept, used),
            'year': year,
            'format': fmt,
            'level': level,
            'availability': av,
        })
    for s in srcs:
        s['fc'] = rng.pick(CUES[s['format']])
        s['lc'] = rng.pick(CUES[s['level']])
        s['vc'] = rng.pick(CUES[s['availability']])
        s['call'] = rng.pick('HMBGLPQ') + str(100 + rng.int(800))
        s['pages'] = str(80 + rng.int(400))
    facts = {
        'course_code': code,
        'min_year': min_year,
        'max_entries': mx,
        'sources': [{kk: s[kk] for kk in ('author', 'title', 'year', 'format', 'level', 'availability')}
                    for s in srcs],
    }
    return rng, code, min_year, mx, srcs, facts


def hits_line(rng):
    if rng.int(3) == 0:
        return ''
    n = 700 + rng.int(2500)
    s = f"{n:,}" if rng.int(2) else str(n)
    return f"Records matched in the keyword search before screening: {s}."


def layout_table(rng, code, min_year, mx, srcs):
    cols = [
        ('author', ['Author', 'Author(s)', 'Lead author']),
        ('title', ['Title', 'Item title']),
        ('year', ['Year', 'Pub. yr', 'Publication year']),
        ('format', ['Format', 'Type', 'Material']),
        ('level', ['Level', 'Reading level']),
        ('avail', ['Availability', 'Holdings', 'Avail.']),
        ('call', ['Call no.', 'Shelf mark']),
        ('pages', ['Pages', 'pp.']),
    ]
    cols = rng.shuffle(cols)
    heads = ['#'] + [rng.pick(h) for _, h in cols]
    lead = '| ' if rng.int(2) else ''
    lines = []
    if rng.int(2):
        lines.append(f"{code} outside reading - catalog export screen")
    else:
        lines.append(f"Library catalog export prepared for {code}, outside reading list")
    lines.append(rng.pick(YEAR_SENT).format(y=min_year) + ' ' + rng.pick(MAX_SENT).format(m=mx))
    h = hits_line(rng)
    if h:
        lines.append(h)
    lines.append('')
    lines.append(lead + ' | '.join(heads))
    for n, s in enumerate(srcs, 1):
        cell = {
            'author': s['author'], 'title': s['title'], 'year': str(s['year']),
            'format': s['fc'], 'level': s['lc'], 'avail': s['vc'],
            'call': s['call'], 'pages': s['pages'],
        }
        lines.append(lead + ' | '.join([str(n)] + [cell[c] for c, _ in cols]))
    lines.append('')
    lines.append('Screen each row and list the accepted items alphabetically by author.')
    return '\n'.join(lines)


PROSE = [
    '{a} wrote "{t}" ({y}); catalogued as {f}, level {l}, holdings: {v}.',
    'Next, {t} by {a}, issued {y}. Format: {f}. Level: {l}. Status: {v}.',
    'The row for {a} gives {t}, {y}, {f}, marked {l}, and {v}.',
    'Entry: {a} - {t} ({y}). Type listed as {f}; reading level {l}; copy status {v}.',
]


def layout_prose(rng, code, min_year, mx, srcs):
    ys = rng.pick(YEAR_SENT).format(y=min_year)
    ms = rng.pick(MAX_SENT).format(m=mx)
    if rng.int(2):
        intro = f"{code} needs an outside reading list. {ys} {ms}"
    else:
        intro = f"The instructor teaching {code} asked the library for outside reading. {ms} {ys}"
    h = hits_line(rng)
    parts = [intro]
    if h:
        parts.append(h)
    parts.append('The catalog export lists these candidates.')
    for s in srcs:
        parts.append(rng.pick(PROSE).format(
            a=s['author'], t=s['title'], y=s['year'], f=s['fc'], l=s['lc'], v=s['vc']))
    parts.append('Please screen them and put the accepted ones in alphabetical order.')
    return ' '.join(parts)


def layout_packet(rng, code, min_year, mx, srcs):
    memo = ('MEMO (instructor to library desk)\n'
            f"Re: {code} outside reading\n"
            + rng.pick(YEAR_SENT).format(y=min_year) + ' '
            + rng.pick(MAX_SENT).format(m=mx)
            + ' Rank accepted items alphabetically by author.')
    cat_lines = ['CATALOG EXPORT - bibliographic records']
    h = hits_line(rng)
    if h:
        cat_lines.append(h)
    for n, s in enumerate(srcs, 1):
        cat_lines.append(f"Rec {n}: {s['author']} | {s['title']} | {s['year']} | {s['fc']} | call {s['call']}")
    hold = ['REFERENCE DESK NOTES - level and holdings']
    for s in srcs:
        hold.append(f"{s['title']}: {s['lc']}; {s['vc']}")
    docs = [memo, '\n'.join(cat_lines), '\n'.join(hold)]
    return '\n\n---\n\n'.join(docs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        rng, code, min_year, mx, srcs, facts = build(a.seed, i)
        layout = (i + a.seed) % 3
        if layout == 0:
            text = layout_table(rng, code, min_year, mx, srcs)
        elif layout == 1:
            text = layout_prose(rng, code, min_year, mx, srcs)
        else:
            text = layout_packet(rng, code, min_year, mx, srcs)
        key = ' '.join(text.lower().split())
        if key in seen:
            continue
        seen.add(key)
        row = {
            'id': f"d-s{a.seed}-t656-{i:02d}",
            'sample_no': 656,
            'input': text,
            'facts': facts,
        }
        print(json.dumps(row))


if __name__ == '__main__':
    main()
