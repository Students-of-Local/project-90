import json
import sys
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation

CENT = Decimal('0.01')


def fail(msg):
    print('FIX: ' + msg)
    sys.exit(1)


def money(v):
    s = str(v).strip().replace('$', '').replace(',', '')
    return Decimal(s).quantize(CENT, rounding=ROUND_HALF_UP)


def parse_reply(raw):
    raw = raw.strip()
    if not raw:
        fail('reply is empty; output one JSON object with patient, payer, date_of_service, copay_type, copay_value, procedures')
    if raw.startswith('```'):
        raw = raw.strip('`').strip()
        if raw.lower().startswith('json'):
            raw = raw[4:].strip()
    try:
        return json.loads(raw)
    except ValueError:
        pass
    i, j = raw.find('{'), raw.rfind('}')
    if i != -1 and j > i:
        try:
            return json.loads(raw[i:j + 1])
        except ValueError:
            pass
    fail('reply is not valid JSON; output one JSON object only')


def copay_amount(data, total):
    ctype = str(data.get('copay_type', '') or '').strip().lower()
    value = str(data.get('copay_value', '') or '').strip()
    legacy_rate = str(data.get('copay_rate', '') or '').strip()
    legacy_flat = str(data.get('copay_flat', '') or '').strip()
    if not value:
        if legacy_rate:
            ctype, value = 'rate', legacy_rate
        elif legacy_flat:
            ctype, value = 'flat', legacy_flat
    if not value:
        fail('copay_value is empty; copy the copay figure from the input (copay_type rate with 0.20, or flat with 10.00)')
    try:
        if ctype == 'flat':
            return money(value)
        if ctype != 'rate':
            fail('copay_type must be "rate" or "flat"')
        pct = value.endswith('%')
        r = Decimal(value.replace('%', '').strip())
        if pct or r > 1:
            r = r / Decimal(100)
        return (total * r).quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        fail('bad copay_value: ' + value)


def main():
    args = sys.argv[1:]
    if len(args) != 2 or args[0] != '--input':
        fail('usage: render.py --input <file>')
    try:
        with open(args[1], encoding='utf-8') as f:
            raw = f.read()
    except (OSError, ValueError) as e:
        fail('cannot read input file: ' + str(e))
    data = parse_reply(raw)
    if not isinstance(data, dict):
        fail('reply must be a JSON object')
    for k in ('patient', 'payer', 'date_of_service', 'procedures'):
        if k not in data:
            fail('missing field: ' + k)
    procs = data['procedures']
    if not isinstance(procs, list) or not procs:
        fail('procedures must be a non-empty list')
    lines = []
    total = Decimal('0.00')
    for p in procs:
        if not isinstance(p, dict) or 'cpt' not in p or 'charge' not in p:
            fail('each procedure needs cpt and charge')
        try:
            c = money(p['charge'])
        except (InvalidOperation, ValueError):
            fail('bad charge value: ' + str(p['charge']))
        lines.append({'cpt': str(p['cpt']), 'charge': str(c)})
        total += c
    total = total.quantize(CENT, rounding=ROUND_HALF_UP)
    copay = copay_amount(data, total)
    out = {
        'patient': str(data['patient']),
        'payer': str(data['payer']),
        'date_of_service': str(data['date_of_service']),
        'lines': lines,
        'total_charge': str(total),
        'patient_copay': str(copay),
    }
    print(json.dumps(out))
    sys.exit(0)


if __name__ == '__main__':
    try:
        main()
    except SystemExit:
        raise
    except BaseException as e:
        print('FIX: internal error (' + type(e).__name__ + '); check the reply is one JSON object with the listed fields')
        sys.exit(1)
