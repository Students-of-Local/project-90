import argparse
import hashlib
import json

NL = chr(10)
POOL = ['Harbor District', 'Upland', 'Mill Creek', 'East Ridge', 'Lakeside', 'North Flats',
        'Cedar Heights', 'Old Town', 'Riverbend Ward', 'Quarry Hill', 'Pine Grove Township',
        'South Bay', 'Granite Park', 'Westmoor']
MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


class R(object):
    def __init__(self, base):
        self.b = base
        self.k = 0

    def u(self):
        d = hashlib.sha256(('%s-%d' % (self.b, self.k)).encode()).digest()
        self.k += 1
        return int.from_bytes(d[:8], 'big')

    def r(self, n):
        return self.u() % n

    def rg(self, a, b):
        return a + self.r(b - a + 1)

    def pick(self, lst):
        return lst[self.r(len(lst))]

    def shuf(self, lst):
        lst = list(lst)
        for i in range(len(lst) - 1, 0, -1):
            j = self.r(i + 1)
            lst[i], lst[j] = lst[j], lst[i]
        return lst


def build(seed, idx):
    g = R('%d-%d' % (seed, idx))
    layout = (idx + seed) % 3
    cm = g.r(2) == 0

    def fm(n):
        if cm and abs(n) >= 1000:
            return '{:,}'.format(n)
        return str(n)

    vmin = g.pick([100, 250, 500, 1000, 1500, 2000])
    vmax = g.pick([5000, 9000, 12000, 20000, 50000, 150000])
    code = g.pick([-9, -99, -999, -1, 99999, 9999, -8, 999999])
    k = g.rg(2, 4)
    names = g.shuf(POOL)[:k]
    pops = [g.rg(40, 900) if g.r(2) == 0 else g.rg(1000, 30000) for _ in names]
    E = names[g.r(k)] if idx % 4 == 1 else None
    nonE = [x for x in names if x != E]
    lo_t = (vmin + 999) // 1000
    hi_t = vmax // 1000

    def vd():
        v = g.rg(vmin, vmax)
        v = min(vmax, max(vmin, (v // 10) * 10))
        while v == code:
            v = v + 1 if v < vmax else v - 1
        return v

    def make(kd):
        if kd == 0:
            return vd(), 'dollars'
        if kd == 1:
            return g.rg(lo_t, hi_t), 'thousands'
        if kd == 2:
            return code, 'dollars'
        if kd == 3:
            raw = g.rg(1, vmin - 1)
            unit = 'dollars'
        elif kd == 4:
            raw = vmax + g.rg(1, vmax)
            unit = 'dollars'
        elif kd == 5:
            raw = -g.rg(2, 900)
            unit = 'dollars'
        elif kd == 6:
            raw = hi_t + 1 + g.rg(0, 400)
            unit = 'thousands'
        else:
            raw = 0
            unit = g.pick(['dollars', 'thousands'])
        if raw == code:
            raw += 1
        return raw, unit

    def addrec(raw, unit, keep):
        st = g.pick(names)
        if keep and st == E:
            st = g.pick(nonE)
        if unit == 'dollars':
            uw = g.pick(['dollars', 'whole dollars'])
        else:
            uw = g.pick(['thousands', 'in thousands'])
        return {'raw': raw, 'unit': unit, 'st': st, 'keep': keep, 'uw': uw,
                'iv': g.rg(1, 40), 'date': '%d %s' % (g.rg(1, 28), g.pick(MON)),
                'mode': g.pick(['web', 'phone', 'paper', 'in person'])}

    kinds = [0, 0, 0, 0, 1, 1, 1, 2, 2, 3, 4, 5, 6, 7, 3, 4]
    n = g.rg(6, 10)
    ks = [0, 1] + [g.pick(kinds) for _ in range(n - 2)]
    base = []
    for kd in ks:
        raw, unit = make(kd)
        base.append(addrec(raw, unit, kd in (0, 1)))
    if idx % 2 == 0:
        cands = [(vmin, True), (vmax, True), (vmin - 1, False), (vmax + 1, False)]
        for c in g.shuf(cands)[:g.rg(2, 3)]:
            base.append(addrec(c[0], 'dollars', c[1]))
    base = g.shuf(base)
    if code >= 0:
        pre = g.pick(['R-', 'HH-', 'F-'])
    else:
        pre = g.pick(['A', 'ID', 'S', 'Q'])
    num = g.rg(100, 800)
    w = g.pick([3, 4])
    for r in base:
        num += g.rg(1, 6)
        r['id'] = pre + str(num).zfill(w)
    recs = list(base)
    ndup = 0 if idx % 5 == 4 else g.rg(1, 2)
    srcs = [r for r in base if r['keep']]
    for _ in range(ndup):
        src = g.pick(srcs)
        d = dict(src)
        d['keep'] = False
        if g.r(2) == 1:
            d['raw'] = vd()
            d['unit'] = 'dollars'
            d['uw'] = g.pick(['dollars', 'whole dollars'])
            d['st'] = g.pick(names)
        d['iv'] = g.rg(1, 40)
        d['date'] = '%d %s' % (g.rg(1, 28), g.pick(MON))
        cur = recs.index(src)
        pos = g.rg(cur + 1, len(recs))
        recs.insert(pos, d)

    # labels
    L_id = g.pick(['Record ID', 'Rec ID', 'ID', 'Case ID'])
    L_st = g.pick(['Stratum', 'Stratum name', 'Strat.', 'Area (stratum)'])
    L_val = g.pick(['Reported value', 'Value', 'Amt', 'Response'])
    L_unit = g.pick(['Unit', 'Unit flag', 'Units'])
    L_pop = g.pick(['Population', 'Frame units', 'Pop.', 'Universe size'])
    L_min = g.pick(['minimum valid value', 'lowest acceptable value', 'floor', 'min'])
    L_max = g.pick(['maximum valid value', 'highest acceptable value', 'cap', 'max'])
    L_code = g.pick(['missing-data code', 'no-answer code', 'code for no response', 'DK/refused code'])
    ds = '$' if g.r(3) == 0 else ''
    a = ds + fm(vmin)
    b = ds + fm(vmax)
    c = fm(code)
    var = g.pick(['Q12 annual spend', 'SPEND_ANN', 'Q7 outlay'])
    cpre = g.pick(['S', 'Z'])
    unit_note = 'dollars = value as written; thousands = value is in thousands of dollars, multiply by 1000'

    def cb_list(title):
        out = []
        if title:
            out.append(title)
        out.append('- ' + L_min + ': ' + a + ' (dollars)')
        out.append('- ' + L_max + ': ' + b + ' (dollars)')
        out.append('- ' + L_code + ': ' + c)
        out.append('- unit flag: ' + unit_note)
        return out

    def cb_compact(title):
        out = []
        if title:
            out.append(title)
        out.append(var + ' | ' + L_min + ' ' + a + ' | ' + L_max + ' ' + b + ' | ' + L_code + ' ' + c)
        out.append('Unit flag: ' + unit_note)
        return out

    def cb_sentence(title):
        s = ('Codebook note: the ' + L_min + ' is ' + a + ' and the ' + L_max + ' is ' + b +
             ' (both in dollars), and ' + c + ' is the ' + L_code + '. Each record carries a unit flag: '
             'dollars means the value is already in dollars, thousands means it is in thousands of dollars.')
        return [s]

    def frame_table(title):
        out = []
        if title:
            out.append(title)
        cols = g.shuf(['code', 'name', 'pop'])
        hd = {'code': 'Code', 'name': L_st, 'pop': L_pop}
        out.append(' | '.join([hd[x] for x in cols]))
        for i, nm in enumerate(names):
            cell = {'code': cpre + str(i + 1), 'name': nm, 'pop': fm(pops[i])}
            out.append(' | '.join([cell[x] for x in cols]))
        return out

    def frame_kv(title):
        out = []
        if title:
            out.append(title)
        for i, nm in enumerate(names):
            out.append(nm + ' | ' + L_pop + ' ' + fm(pops[i]) + ' | stratum code ' + cpre + str(i + 1))
        return out

    def frame_prose(title):
        items = [nm + ' holds ' + fm(pops[i]) + ' units' for i, nm in enumerate(names)]
        body = ', '.join(items[:-1]) + ' and ' + items[-1] if len(items) > 1 else items[0]
        pf = g.pick(['The sampling frame lists it this way: ', 'According to the frame, ', ''])
        return [pf + body + '.']

    ex_all = ['iv', 'date', 'mode']

    def raw_table(title):
        out = []
        if title:
            out.append(title)
        cols = ['id', 'st', 'val', 'unit'] + g.shuf(ex_all)[:g.rg(1, 3)]
        cols = g.shuf(cols)
        hd = {'id': L_id, 'st': L_st, 'val': L_val, 'unit': L_unit, 'iv': 'Interviewer',
              'date': 'Keyed', 'mode': 'Mode'}
        out.append(' | '.join([hd[x] for x in cols]))
        for r in recs:
            cell = {'id': r['id'], 'st': r['st'], 'val': fm(r['raw']), 'unit': r['uw'],
                    'iv': 'iv' + str(r['iv']), 'date': r['date'], 'mode': r['mode']}
            out.append(' | '.join([cell[x] for x in cols]))
        return out

    def raw_kv(title):
        out = []
        if title:
            out.append(title)
        for r in recs:
            parts = [L_st + ': ' + r['st'], L_val + ': ' + fm(r['raw']), L_unit + ': ' + r['uw'],
                     g.pick(['keyed ' + r['date'], 'iv' + str(r['iv']), 'mode ' + r['mode']])]
            out.append(' | '.join([r['id']] + g.shuf(parts)))
        return out

    vl = L_val.lower()

    def raw_prose(title):
        sents = []
        if g.r(2) == 0:
            sents.append('The raw file, in file order, holds these returns.')
        for r in recs:
            t = g.r(3)
            v = fm(r['raw'])
            if t == 0:
                sents.append('%s was collected in %s by interviewer iv%d on %s; the %s is %s, unit flag %s.' % (
                    r['id'], r['st'], r['iv'], r['date'], vl, v, r['uw']))
            elif t == 1:
                sents.append('In %s, form %s (interviewer iv%d, %s) came back with %s %s, unit flag %s.' % (
                    r['st'], r['id'], r['iv'], r['date'], vl, v, r['uw']))
            else:
                sents.append('Form %s: %s respondent, %s %s (%s), keyed %s.' % (
                    r['id'], r['st'], vl, v, r['uw'], r['date']))
        return [' '.join(sents)]

    request = g.pick([
        'Please clean this file: flag each record as keep, duplicate, missing or out of range, convert units to dollars, then weight the kept records by stratum.',
        'Task: prepare these data for analysis (checks, unit adjustment, stratum weights and weighted totals).',
        'Can you get this ready for processing - check for bad records, adjust the units and apply the stratum weights?'])

    parts = []
    if layout == 0:
        order = g.shuf(['cb', 'fr', 'raw'])
        titled = g.r(3) != 0
        heads = {'cb': 'Codebook', 'fr': 'Stratum population table',
                 'raw': 'Raw data file (%d rows)' % len(recs)}
        if g.r(2) == 0:
            parts.append('SURVEY EXTRACT - household spending study, wave %d' % g.rg(1, 6))
        for key in order:
            ttl = heads[key] if titled else None
            if key == 'cb':
                blk = g.pick([cb_list, cb_compact])(ttl)
            elif key == 'fr':
                blk = g.pick([frame_table, frame_kv])(ttl)
            else:
                blk = g.pick([raw_table, raw_kv])(ttl)
            parts.append(NL.join(blk))
        parts.append(request)
    elif layout == 1:
        order = g.shuf(['cb', 'fr', 'raw'])
        for key in order:
            if key == 'cb':
                blk = cb_sentence(None)
            elif key == 'fr':
                blk = frame_prose(None)
            else:
                blk = raw_prose(None)
            parts.append(NL.join(blk))
        parts.append(request)
    else:
        parts.append('=== PACKET: spending survey, wave %d ===' % g.rg(1, 6))
        parts.append('Cover note from the field office: the export below was taken straight from the collection system and has not been edited; frame counts come from the %d register.' % g.rg(2021, 2024))
        order = g.shuf(['cb', 'fr', 'raw'])
        titles = {'cb': 'Codebook extract', 'fr': 'Stratum population table',
                  'raw': 'Raw data export'}
        for i, key in enumerate(order):
            ttl = 'DOC %d - %s' % (i + 1, titles[key])
            if key == 'cb':
                blk = g.pick([cb_list, cb_compact])(ttl)
            elif key == 'fr':
                blk = g.pick([frame_table, frame_kv])(ttl)
            else:
                blk = g.pick([raw_table, raw_kv])(ttl)
            parts.append(NL.join(blk))
        parts.append(request)
    text = (NL + NL).join(parts)
    facts = {
        'valid_min': vmin,
        'valid_max': vmax,
        'missing_code': code,
        'strata': [{'name': names[i], 'population': pops[i]} for i in range(len(names))],
        'records': [{'record_id': r['id'], 'stratum': r['st'], 'raw_value': r['raw'],
                     'unit': r['unit']} for r in recs],
    }
    return text, facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--per-task', type=int, default=10)
    args = ap.parse_args()
    for idx in range(args.per_task):
        text, facts = build(args.seed, idx)
        row = {'id': 'd-s%d-t274-%02d' % (args.seed, idx), 'sample_no': 274,
               'input': text, 'facts': facts}
        print(json.dumps(row))


if __name__ == '__main__':
    main()
