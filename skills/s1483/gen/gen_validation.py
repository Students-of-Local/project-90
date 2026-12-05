import argparse
import hashlib
import json

NL = chr(10)
LETTERS = 'ABCDEFGHIJ'
AIRCRAFTS = ['Harbor Freighter 300', 'Northline Cargo 220', 'Vantage Airlift 7', 'Meridian Hauler 410', 'Cobalt Transport 9', 'Pinecrest Freighter 12', 'Silver Bay Carrier 5', 'Larkspur Cargo 8', 'Redwood Airlift 6', 'Granite Hauler 15']
COMPS = ['Compartment A1', 'Compartment B2', 'Compartment C3', 'Compartment D4', 'Forward Bay', 'Aft Bay', 'Compartment 1', 'Compartment 2', 'Bay A', 'Bay B', 'Main Deck', 'Lower Deck']
LIMITS = [1500, 3000, 4500, 5200, 6000, 2750.5, 4800, 3600, 2200, 5000]

def h(seed, n, i, salt):
    s = f'{seed}-{n}-{i}-{salt}'.encode()
    return int.from_bytes(hashlib.sha256(s).digest()[:8], 'big')

def fmt(x):
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    if isinstance(x, int):
        return f'{x:,}'
    return f'{x:,.1f}'

def t1(facts, docid):
    lines = [docid, 'AIRCRAFT LOAD MANIFEST', 'Aircraft: ' + facts['aircraft'], '', 'COMPARTMENT CHART', 'Compartment | maximum permitted load']
    for c in facts['compartments']:
        lines.append('%s | %s kg' % (c['name'], fmt(c['limit_kg'])))
    lines.append('')
    lines.append('CARGO MANIFEST')
    for c in facts['compartments']:
        ws = ', '.join('%s kg' % fmt(w) for w in c['piece_weights_kg'])
        lines.append('%s: %s' % (c['name'], ws))
    return NL.join(lines)

def t2(facts, docid):
    lines = [docid, 'LOAD PLANNING PACKET', 'Aircraft type: ' + facts['aircraft'], '', 'CHART LIMITS']
    for c in facts['compartments']:
        lines.append('%s maximum %s kg' % (c['name'], fmt(c['limit_kg'])))
    lines.append('')
    lines.append('PIECE REGISTER')
    for c in facts['compartments']:
        ws = ', '.join('%s kg' % fmt(w) for w in c['piece_weights_kg'])
        lines.append('%s pieces: %s' % (c['name'], ws))
    return NL.join(lines)

def t3(facts, docid):
    lines = [docid, 'COMPUTER PRINTOUT - CARGO LIMITS AND PIECES', 'aircraft=' + facts['aircraft'], 'chart']
    for c in facts['compartments']:
        lines.append('%s,%s' % (c['name'], fmt(c['limit_kg'])))
    lines.append('manifest')
    for c in facts['compartments']:
        ws = ', '.join(fmt(w) for w in c['piece_weights_kg'])
        lines.append('%s,%s' % (c['name'], ws))
    return NL.join(lines)

def t4(facts, docid):
    lines = [docid, 'DISPATCH MEMO', 'To: Load Control', 'Aircraft: ' + facts['aircraft'], 'Chart extract follows.']
    for c in facts['compartments']:
        lines.append('%s limit %s kg' % (c['name'], fmt(c['limit_kg'])))
    lines.append('Manifest assignments:')
    for c in facts['compartments']:
        ws = ', '.join('%s kg' % fmt(w) for w in c['piece_weights_kg'])
        lines.append('%s -> %s' % (c['name'], ws))
    return NL.join(lines)

def t5(facts, docid):
    lines = [docid, 'AIRCRAFT CARGO WORKSHEET', 'Aircraft: ' + facts['aircraft'], '', 'COMPARTMENT | LIMIT KG | PIECE WEIGHTS KG']
    for c in facts['compartments']:
        ws = ', '.join(fmt(w) for w in c['piece_weights_kg'])
        lines.append('%s | %s | %s' % (c['name'], fmt(c['limit_kg']), ws))
    return NL.join(lines)

def t6(facts, docid):
    lines = [docid, 'DELIVERY LOG', 'Aircraft: ' + facts['aircraft'], 'Compartment chart and accepted pieces:']
    for c in facts['compartments']:
        lines.append('%s chart limit %s kg' % (c['name'], fmt(c['limit_kg'])))
    for c in facts['compartments']:
        ws = ', '.join('%s kg' % fmt(w) for w in c['piece_weights_kg'])
        lines.append('%s accepted: %s' % (c['name'], ws))
    return NL.join(lines)

def t7(facts, docid):
    lines = [docid, 'PACKING LIST', 'Aircraft: ' + facts['aircraft'], 'Chart:']
    for c in facts['compartments']:
        lines.append('%s max %s kg' % (c['name'], fmt(c['limit_kg'])))
    lines.append('Pieces by compartment:')
    for c in facts['compartments']:
        ws = ', '.join(fmt(w) for w in c['piece_weights_kg'])
        lines.append('%s: %s' % (c['name'], ws))
    return NL.join(lines)

def t8(facts, docid):
    lines = [docid, 'RAMP LOAD PLAN', 'Aircraft: ' + facts['aircraft'], 'Limits from chart:']
    for c in facts['compartments']:
        lines.append('%s %s kg max' % (c['name'], fmt(c['limit_kg'])))
    lines.append('Piece weights:')
    for c in facts['compartments']:
        ws = ', '.join('%s kg' % fmt(w) for w in c['piece_weights_kg'])
        lines.append('%s %s' % (c['name'], ws))
    return NL.join(lines)

def t9(facts, docid):
    lines = [docid, 'CARGO ACCEPTANCE RECORD', 'Aircraft: ' + facts['aircraft'], 'Compartment limits:']
    for c in facts['compartments']:
        lines.append('%s limit %s kg' % (c['name'], fmt(c['limit_kg'])))
    lines.append('Weighed pieces:')
    for c in facts['compartments']:
        ws = ', '.join(fmt(w) for w in c['piece_weights_kg'])
        lines.append('%s %s' % (c['name'], ws))
    return NL.join(lines)

def t10(facts, docid):
    lines = [docid, 'LOAD INSTRUCTION', 'Aircraft: ' + facts['aircraft'], 'Chart values:']
    for c in facts['compartments']:
        lines.append('%s maximum permitted %s kg' % (c['name'], fmt(c['limit_kg'])))
    lines.append('Manifest piece weights:')
    for c in facts['compartments']:
        ws = ', '.join('%s kg' % fmt(w) for w in c['piece_weights_kg'])
        lines.append('%s: %s' % (c['name'], ws))
    return NL.join(lines)

TEMPLATES = [t1, t2, t3, t4, t5, t6, t7, t8, t9, t10]

def make_row(seed, n, i):
    aircraft = AIRCRAFTS[h(seed, n, i, 'ac') % len(AIRCRAFTS)]
    count = 2 + h(seed, n, i, 'cc') % 3
    start = h(seed, n, i, 'cs') % len(COMPS)
    comps = []
    for j in range(count):
        name = COMPS[(start + j) % len(COMPS)]
        limit = LIMITS[h(seed, n, i, 'cl' + str(j)) % len(LIMITS)]
        pcount = 1 + h(seed, n, i, 'pc' + str(j)) % 3
        weights = []
        for k in range(pcount):
            tenths = 100 + h(seed, n, i, 'w' + str(j) + '-' + str(k)) % 45000
            w = tenths / 10.0
            if w.is_integer():
                w = int(w)
            weights.append(w)
        comps.append({'name': name, 'limit_kg': limit, 'piece_weights_kg': weights})
    facts = {'aircraft': aircraft, 'compartments': comps}
    docid = 'DOC-LP-1483-' + LETTERS[i]
    text = TEMPLATES[i](facts, docid)
    rid = 'v-1483-%02d-%s' % (i, hashlib.sha256(f'{seed}-{n}-{i}'.encode()).hexdigest()[:6])
    return {'id': rid, 'sample_no': n, 'input': text, 'facts': facts}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--seed', required=True)
    p.add_argument('--per-task', type=int, default=10)
    a = p.parse_args()
    for i in range(a.per_task):
        row = make_row(a.seed, 1483, i)
        print(json.dumps(row, separators=(',', ':')))

if __name__ == '__main__':
    main()
