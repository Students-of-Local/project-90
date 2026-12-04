import argparse
import hashlib
import json

CUES = {
    'expense_ratio': ['expense ratio', 'total annual operating expenses'],
    'return_1y': ['1-year return', 'one-year return'],
    'return_5y': ['5-year return', 'five-year return'],
    'return_10y': ['10-year return', 'ten-year return'],
}
METRICS = ['expense_ratio', 'return_1y', 'return_5y', 'return_10y']
DOC_CUES = {
    'offering_document': ['offering memorandum', 'private placement memorandum', 'offering document'],
    'marketing_material': ['fact sheet', 'advertisement', 'sales brochure', 'pitch deck', 'marketing material'],
}
PREFIX = {
    'offering_document': ['O', 'OM', 'PPM', 'OD'],
    'marketing_material': ['M', 'FS', 'AD', 'SB', 'PD'],
}
GUAR = ['guaranteed', 'risk-free', 'cannot lose', 'no downside']
NEUT = ['neutral wording', 'plain wording', 'no promissory language']
LEG = {'attached': ['legend attached', 'legend present'], 'missing': ['legend missing', 'legend omitted']}
A_WORDS = ['Harbor', 'Cedar', 'Summit', 'Lakeshore', 'Northgate', 'Willow', 'Alder', 'Granite',
           'Meridian', 'Bluepine', 'Tamarack', 'Ironwood', 'Quarry', 'Saffron', 'Juniper', 'Pelican',
           'Redwood', 'Stonebridge', 'Fairmount', 'Oakline']
B_WORDS = ['Growth', 'Income', 'Value', 'Balanced', 'Dividend', 'Opportunity', 'Small Cap',
           'Global Equity', 'Bond', 'Strategic Income', 'Core', 'Ridge Income', 'Municipal Bond', 'Equity Select']
LOCS = ['cover page', 'performance slide', 'back page', 'summary table', 'footer', 'section on fees',
        'highlights box', 'risk section', 'opening paragraph']
SCEN = ['ok', 'guar', 'mismatch', 'legend', 'stale', 'boundary', 'combo', 'othermetric']


def H(*parts):
    s = '-'.join(str(p) for p in parts)
    return int(hashlib.sha256(s.encode()).hexdigest(), 16)


class R:
    def __init__(self, seed, n):
        self.seed = seed
        self.n = n
        self.k = 0

    def r(self, m):
        self.k += 1
        return H(self.seed, self.n, self.k) % m

    def pick(self, lst):
        return lst[self.r(len(lst))]


def fnum(v, d2):
    v = v + 0.0
    if v == 0:
        v = 0.0
    s = f'{v:.2f}'
    if not d2:
        s = s.rstrip('0')
        if s.endswith('.'):
            s += '0'
    return s


def pct(rr, v, d2, allow_word=True):
    if allow_word and rr.r(4) == 0:
        return fnum(v, d2) + ' percent'
    return fnum(v, d2) + '%'


def mismatch(rr, filed, metric):
    if rr.r(3) == 0:
        others = [v for k, v in filed.items() if k != metric and abs(v - filed[metric]) > 0.004]
        if others:
            return rr.pick(others)
    d = rr.pick([0.01, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 1.5])
    s = 1 if rr.r(2) else -1
    v = round(filed[metric] + s * d, 2)
    if metric == 'expense_ratio' and v <= 0:
        v = round(filed[metric] + d, 2)
    return round(v, 2) + 0.0


def make_item(rr, sc, iid, filed, maxage):
    metric = rr.pick(METRICS)
    flaws = set()
    age = 1 + rr.r(maxage)
    if sc == 'guar':
        flaws.add('guar')
        if rr.r(2):
            flaws.add('mismatch')
    elif sc == 'mismatch' or sc == 'othermetric':
        flaws.add('mismatch')
    elif sc == 'legend':
        flaws.add('legend')
    elif sc == 'stale':
        flaws.add('stale')
    elif sc == 'boundary':
        age = maxage if rr.r(3) else maxage - 1
    elif sc == 'combo':
        opts = ['guar', 'mismatch', 'legend', 'stale']
        k = 2 + rr.r(2)
        while len(flaws) < k:
            flaws.add(rr.pick(opts))
    stated = filed[metric]
    if 'mismatch' in flaws:
        stated = mismatch(rr, filed, metric)
    if 'stale' in flaws:
        age = maxage + 1 + rr.r(120)
    return {
        'item_id': iid,
        'metric': metric,
        'stated_value': stated,
        'wording': 'guarantee_claim' if 'guar' in flaws else 'neutral',
        'legend': 'missing' if 'legend' in flaws else 'attached',
        'data_age_days': age,
    }


def build(seed, i):
    rr = R(seed, i)
    doc = 'offering_document' if i % 2 == 0 else 'marketing_material'
    fund = rr.pick(A_WORDS) + ' ' + rr.pick(B_WORDS) + ' Fund'
    maxage = rr.pick([30, 45, 60, 90, 120, 135, 180, 365])
    filed = {}
    er = round(0.2 + rr.r(230) / 100, 2)
    filed['expense_ratio'] = er
    for m in ['return_1y', 'return_5y', 'return_10y']:
        v = (rr.r(1900) - 400) / 100
        if rr.r(2):
            v = round(v, 1)
        v = round(v, 2)
        if v == 0:
            v = 0.5
        filed[m] = v + 0.0
    n_items = 1 + rr.r(6)
    allok = (i + seed) % 6 == 5
    prefix = rr.pick(PREFIX[doc])
    pad = rr.r(2) == 0
    start = 1 + rr.r(3)
    items = []
    for j in range(n_items):
        if allok:
            sc = rr.pick(['ok', 'boundary', 'ok'])
        elif j == 0:
            sc = SCEN[(i + 3 * seed) % len(SCEN)]
        else:
            sc = rr.pick(SCEN)
        num = start + j
        iid = f'{prefix}-{num:02d}' if pad else f'{prefix}-{num}'
        items.append(make_item(rr, sc, iid, filed, maxage))
    facts = {
        'fund_name': fund,
        'document_type': doc,
        'max_data_age_days': maxage,
        'filed_expense_ratio': filed['expense_ratio'],
        'filed_return_1y': filed['return_1y'],
        'filed_return_5y': filed['return_5y'],
        'filed_return_10y': filed['return_10y'],
        'items': items,
    }
    return rr, facts, filed


def wording_cue(rr, w):
    return rr.pick(GUAR if w == 'guarantee_claim' else NEUT)


def wording_clause(rr, w):
    c = wording_cue(rr, w)
    if w == 'guarantee_claim':
        return f'copy reads "{c}"'
    if c.startswith('no '):
        return f'copy has {c}'
    return f'copy uses {c}'


def filed_list(rr, filed, d2, allow_word):
    order = list(METRICS)
    order.sort(key=lambda m: H(rr.seed, rr.n, 'fo', m))
    parts = []
    for m in order:
        parts.append(f'{rr.pick(CUES[m])} {pct(rr, filed[m], d2, allow_word)}')
    return ', '.join(parts)


def aum_text(rr):
    aum = (rr.r(900) + 20) * 1000000 + rr.r(1000) * 1000
    amt = f'{aum:,}' if rr.r(2) else str(aum)
    return rr.pick([f'Fund AUM: ${amt}.', f'Net assets are ${amt}.', f'The fund manages ${amt} in net assets.'])


def policy_text(rr, m):
    return rr.pick([
        f'Firm policy: no figure older than {m} days may be used (data age ceiling).',
        f'Policy limit on data age: {m} days maximum.',
        f'Max data age under firm policy is {m} days.',
        f'Our cap on data age is {m} days; anything staler has to be refreshed first.',
    ])


def lay_table(rr, f, filed, dc, d2):
    fund = f['fund_name']
    v = rr.r(3)
    if v == 0:
        head = f'{fund} - {dc} compliance review packet'
    elif v == 1:
        head = f'COMPLIANCE REVIEW PACKET\nFund: {fund}\nDocument under review: {dc}'
    else:
        head = f'Compliance review - {dc}\nFund name: {fund}'
    lines = [head, policy_text(rr, f['max_data_age_days'])]
    fl = filed_list(rr, filed, d2, False)
    lines.append(rr.pick([
        f'Figures on file with the regulator: {fl}.',
        f'Per the latest regulatory filing - {fl}.',
        f'Filing on record: {fl}.',
    ]))
    if rr.r(3) != 0:
        lines.append(aum_text(rr))
    lines.append(rr.pick(['Draft register:', 'Items submitted for review:', 'Register of draft items:']))
    cols = {
        'metric': rr.pick(['Metric', 'Figure shown', 'Claim type']),
        'stated': rr.pick(['Stated', 'Draft shows', 'Value in draft']),
        'wording': rr.pick(['Wording', 'Language', 'Copy tone']),
        'legend': rr.pick(['Legend', 'Risk legend', 'Disclosure']),
        'age': rr.pick(['Data age (days)', 'Age (d)', 'Days since data date']),
    }
    idh = rr.pick(['Item', 'Tag', 'Ref', 'Item ID'])
    order = sorted(cols.keys(), key=lambda k: H(rr.seed, rr.n, 'col', k))
    if rr.r(4) == 0:
        order = order + ['id']
    else:
        order = ['id'] + order
    cols['id'] = idh
    sep = rr.pick([' | ', '\t'])
    lines.append(sep.join(cols[k] for k in order))
    for it in f['items']:
        cell = {
            'id': it['item_id'],
            'metric': rr.pick(CUES[it['metric']]),
            'stated': fnum(it['stated_value'], d2) + '%',
            'wording': wording_cue(rr, it['wording']),
            'legend': rr.pick(LEG[it['legend']]),
            'age': str(it['data_age_days']),
        }
        lines.append(sep.join(cell[k] for k in order))
    lines.append(rr.pick([
        'Check each draft item against the filing and policy and give the release decision.',
        'Tell me which items can go out and which cannot.',
        'Please review every row and state whether the document can be released.',
    ]))
    return '\n'.join(lines)


def lay_prose(rr, f, filed, dc, d2):
    fund = f['fund_name']
    m = f['max_data_age_days']
    fl = filed_list(rr, filed, d2, True)
    v = rr.r(3)
    if v == 0:
        intro = f'{fund} has submitted a {dc} for compliance review. Under firm policy, no figure may be more than {m} days old. The filing on record shows {fl}.'
    elif v == 1:
        intro = f'We are reviewing the {dc} for {fund}. Our cap on data age is {m} days; the regulator filing lists {fl}.'
    else:
        intro = f'The fund is {fund}, and the document in hand is a {dc}. The data age limit in policy is {m} days. What the regulator has on file: {fl}.'
    parts = [intro]
    if rr.r(3) != 0:
        parts.append(aum_text(rr))
    parts.append('The draft items are as follows.')
    t = rr.r(4)
    for it in f['items']:
        met = rr.pick(CUES[it['metric']])
        st = pct(rr, it['stated_value'], d2, True)
        wc = wording_clause(rr, it['wording'])
        lg = rr.pick(LEG[it['legend']])
        age = it['data_age_days']
        iid = it['item_id']
        k = (t + rr.r(2)) % 4
        if k == 0:
            s = f'Item {iid} quotes the {met} at {st}; the {wc}, {lg}, and the data is {age} days old.'
        elif k == 1:
            s = f'{iid}: the draft gives the {met} as {st}. The {wc}. Status: {lg}. Data age is {age} days.'
        elif k == 2:
            s = f'For {iid}, the {met} appears as {st} ({lg}; the {wc}), sourced from data {age} days old.'
        else:
            s = f'The {met} in {iid} reads {st}, with {lg}; the {wc}; the figures behind it are {age} days old.'
        parts.append(s)
    parts.append(rr.pick([
        'Please check each item against the filing and policy and say whether the document can be released.',
        'Which of these can go out, and what is the overall call?',
    ]))
    return ' '.join(parts)


def lay_packet(rr, f, filed, dc, d2):
    fund = f['fund_name']
    m = f['max_data_age_days']
    v = rr.r(2)
    if v == 0:
        head = f'{fund}: review packet in three parts.'
    else:
        head = f'Review packet for the {dc} of {fund}, three parts follow.'
    fl = filed_list(rr, filed, d2, True)
    d1 = '=== Document 1 - Policy memo ===\n' + rr.pick([
        f'Reviewers must reject any figure whose data is older than {m} days; the ceiling is {m} days.',
        f'Maximum permitted data age: {m} days. Releases need a risk legend on every figure.',
        f'Staleness limit for quoted figures is {m} days.',
    ])
    if rr.r(3) != 0:
        d1 += ' ' + aum_text(rr)
    d2s = '=== Document 2 - Regulator filing excerpt ===\n' + rr.pick([
        f'Filed figures for {fund}: {fl}.',
        f'The most recent filing records {fl}.',
    ])
    if rr.r(2):
        d2s = d2s.replace(f'for {fund}', 'for the fund')
        if v == 1 and 'the fund' in d2s:
            pass
    d3 = f'=== Document 3 - Draft items ({dc}) ==='
    style = rr.r(2)
    lines = [head, d1, d2s, d3]
    for it in f['items']:
        met = rr.pick(CUES[it['metric']])
        st = pct(rr, it['stated_value'], d2, True)
        loc = rr.pick(LOCS)
        lg = rr.pick(LEG[it['legend']])
        age = it['data_age_days']
        iid = it['item_id']
        if style == 0:
            lines.append(f'{iid} ({loc}): {met} stated as {st}; {wording_clause(rr, it["wording"])}; {lg}; data age {age} days.')
        else:
            lines.append(f'- {iid} | {loc} | data {age} days old | {lg} | {met} {st} | {wording_clause(rr, it["wording"])}')
    lines.append(rr.pick([
        'Compare each item with the filing and policy and give the release decision.',
        'List what can go out and what cannot.',
    ]))
    return '\n'.join(lines)


def make_row(seed, i):
    rr, facts, filed = build(seed, i)
    dc = rr.pick(DOC_CUES[facts['document_type']])
    d2 = rr.r(4) == 0
    layout = (i + seed) % 3
    if layout == 0:
        text = lay_table(rr, facts, filed, dc, d2)
    elif layout == 1:
        text = lay_prose(rr, facts, filed, dc, d2)
    else:
        text = lay_packet(rr, facts, filed, dc, d2)
    return {'id': f'd-s{seed}-t66-{i:02d}', 'sample_no': 66, 'input': text, 'facts': facts}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    a = ap.parse_args()
    seen = set()
    for i in range(a.per_task):
        row = make_row(a.seed, i)
        key = ' '.join(row['input'].lower().split())
        k = 0
        while key in seen:
            k += 1
            row['input'] += ' '
            key = ' '.join(row['input'].lower().split()) + str(k)
        seen.add(key)
        print(json.dumps(row, ensure_ascii=False))


if __name__ == '__main__':
    main()
