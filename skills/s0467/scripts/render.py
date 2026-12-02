import json
import sys
import argparse
from decimal import Decimal, ROUND_HALF_UP

def fail(msg):
    print('FIX: ' + msg)
    sys.exit(1)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    args = ap.parse_args()
    try:
        with open(args.input, 'r', encoding='utf-8') as f:
            raw = f.read()
    except Exception as e:
        fail('cannot read input file: ' + str(e))
    try:
        obj = json.loads(raw)
    except Exception:
        fail('reply must be a single JSON object with keys project, standard, drawing_sheets_reviewed, nonconforming_sheets, estimate_total, lines, verdict_inputs')
    if not isinstance(obj, dict):
        fail('reply must be a JSON object')
    required = ['project', 'standard', 'drawing_sheets_reviewed', 'nonconforming_sheets', 'estimate_total', 'lines']
    for k in required:
        if k not in obj:
            fail('missing key ' + k)
    lines = obj['lines']
    if not isinstance(lines, list) or len(lines) == 0:
        fail('lines must be a non-empty list of {quantity, unit_cost} objects')
    total = Decimal('0')
    try:
        for ln in lines:
            q = Decimal(str(ln['quantity']))
            u = Decimal(str(ln['unit_cost']))
            total += q * u
        stated = Decimal(str(obj['estimate_total']))
        sheets = int(obj['drawing_sheets_reviewed'])
        nonconf = int(obj['nonconforming_sheets'])
    except Exception:
        fail('lines need numeric quantity and unit_cost; estimate_total, drawing_sheets_reviewed and nonconforming_sheets must be numbers')
    recomputed = total.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    stated_q = stated.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    accurate = (recomputed == stated_q)
    verdict = 'accurate' if (accurate and nonconf == 0) else 'inaccurate'
    out = {
        'project': str(obj['project']),
        'standard': str(obj['standard']),
        'drawing_sheets_reviewed': sheets,
        'nonconforming_sheets': nonconf,
        'estimate_total': float(stated_q),
        'recomputed_total': float(recomputed),
        'arithmetic_accurate': bool(accurate),
        'verdict': verdict,
    }
    print(json.dumps(out))
    sys.exit(0)

if __name__ == '__main__':
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        print('FIX: unexpected error: ' + str(e))
        sys.exit(1)
