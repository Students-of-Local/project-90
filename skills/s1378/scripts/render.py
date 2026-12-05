from __future__ import annotations

import argparse
import json
import re
import sys


class Bad(Exception):
    pass


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float('inf')


def parse(text):
    t = text.strip()
    if not t:
        raise Bad('the reply is empty; answer with one JSON object')
    t = re.sub(r'^```[a-zA-Z]*\s*', '', t)
    t = re.sub(r'\s*```$', '', t).strip()
    try:
        return json.loads(t)
    except Exception:
        pass
    a = t.find('{')
    b = t.rfind('}')
    if a >= 0 and b > a:
        try:
            return json.loads(t[a:b + 1])
        except Exception:
            pass
    raise Bad('the reply is not valid JSON; answer with one JSON object only')


def compute(d):
    if not isinstance(d, dict):
        raise Bad('the reply must be a JSON object')
    for k in ('batch_id', 'target_units', 'measured_output', 'requirements'):
        if k not in d:
            raise Bad('missing key "%s"; keys are batch_id, target_units, measured_output, requirements' % k)
    bid = d['batch_id']
    if not isinstance(bid, str) or not bid.strip():
        raise Bad('batch_id must be a non-empty string copied from the log')
    tu = d['target_units']
    mo = d['measured_output']
    if not is_num(tu):
        raise Bad('target_units must be a plain JSON number (no quotes, no commas)')
    if not is_num(mo):
        raise Bad('measured_output must be a plain JSON number (0 if none recorded)')
    if tu <= 0:
        raise Bad('target_units must be greater than 0 (use the scheduled/target amount, not the measured output)')
    if mo < 0:
        raise Bad('measured_output must not be negative')
    reqs = d['requirements']
    if not isinstance(reqs, list) or not reqs:
        raise Bad('requirements must be a non-empty list of {name, quantity_per_unit}')
    out = []
    for i, r in enumerate(reqs):
        if not isinstance(r, dict):
            raise Bad('requirements[%d] must be an object with name and quantity_per_unit' % i)
        name = r.get('name')
        q = r.get('quantity_per_unit')
        if not isinstance(name, str) or not name.strip():
            raise Bad('requirements[%d].name must be the ingredient name string' % i)
        if not is_num(q):
            raise Bad('requirements[%d].quantity_per_unit must be a plain JSON number (the rate per unit)' % i)
        out.append({'name': name, 'quantity': round(float(q) * float(tu), 2)})
    y = round(float(mo) / float(tu) * 100, 2) if mo else 0.0
    return {'batch_id': bid, 'requirements': out, 'yield_percent': float(y)}


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument('--input', required=True)
        args = ap.parse_args()
        with open(args.input, 'r', encoding='utf-8', errors='replace') as f:
            text = f.read()
        res = compute(parse(text))
        print(json.dumps(res))
        return 0
    except Bad as e:
        print('FIX: ' + str(e))
        return 1
    except BaseException as e:
        print('FIX: could not process the reply (%s); answer with one JSON object with batch_id, target_units, measured_output, requirements' % type(e).__name__)
        return 1


if __name__ == '__main__':
    code = main()
    sys.exit(0 if code == 0 else 1)
