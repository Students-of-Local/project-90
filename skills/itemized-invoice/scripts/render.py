import sys
import re
import json
import argparse
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation


class Fix(Exception):
    pass


def q2(d):
    return d.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def dec(s):
    try:
        return Decimal(s.replace(',', ''))
    except (InvalidOperation, ValueError):
        raise Fix('could not read the number %r in items_text' % s)


def parse(text):
    t = text.strip()
    if not t:
        raise Fix('reply is empty; output one JSON object')
    try:
        return json.loads(t)
    except Exception:
        pass
    a, b = t.find('{'), t.rfind('}')
    if a >= 0 and b > a:
        try:
            return json.loads(t[a:b + 1])
        except Exception:
            pass
    raise Fix('reply is not valid JSON; output only one JSON object')


NUM = r'(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?'
ITEM = re.compile(r'^\s*(?:items?\s*:\s*)?(.+?)\s+x\s*(' + NUM + r')\s+at\s*\$?\s*(' + NUM + r')(.*)$',
                  re.S | re.I)
PCT = r'(\d+(?:\.\d+)?)'


def parse_items(text):
    pieces = text.split(';')
    lines = []
    tail = ''
    for p in pieces:
        if not p.strip():
            continue
        m = ITEM.match(p)
        if not m:
            if lines and re.search(r'tax|discount', p, re.I):
                tail += ' ' + p
                continue
            raise Fix('could not read item %r; each item must look like "Name x2 at 10.00"' % p.strip())
        desc = m.group(1).strip()
        lines.append((desc, dec(m.group(2)), dec(m.group(3))))
        tail += ' ' + m.group(4)
    if not lines:
        raise Fix('items_text has no items; copy everything after "Items:"')
    return lines, tail


def parse_tail(tail):
    dp = Decimal('0')
    da = Decimal('0')
    tp = Decimal('0')
    m = re.search(PCT + r'\s*%\s*(?:discount|off)', tail, re.I)
    if m:
        dp = dec(m.group(1))
    else:
        m = re.search(r'\$\s*(' + NUM + r')\s*(?:discount|off)', tail, re.I) or \
            re.search(r'discount\s*(?:of|:)?\s*\$\s*(' + NUM + r')', tail, re.I)
        if m:
            da = dec(m.group(1))
    m = re.search(PCT + r'\s*%\s*(?:sales\s+)?(?:vat\s+)?tax', tail, re.I) or \
        re.search(r'tax[^\d%]{0,12}' + PCT + r'\s*%', tail, re.I)
    if m:
        tp = dec(m.group(1))
    return dp, da, tp


def build(data):
    if not isinstance(data, dict):
        raise Fix('reply must be a JSON object')
    for k in ('invoice_no', 'seller', 'customer', 'items_text'):
        if not isinstance(data.get(k), str):
            raise Fix('%s must be a string copied from the input' % k)
    if not data['items_text'].strip():
        raise Fix('items_text is empty; copy everything after "Items:"')
    items, tail = parse_items(data['items_text'])
    out_lines = []
    subtotal = Decimal('0')
    for desc, qty, price in items:
        lt = q2(qty * price)
        subtotal += lt
        out_lines.append({'description': desc, 'quantity': float(qty),
                          'unit_price': float(price), 'line_total': float(lt)})
    dp, da, tp = parse_tail(tail)
    if dp > 0:
        discount = q2(subtotal * dp / Decimal(100))
    else:
        discount = q2(da)
    taxable = subtotal - discount
    tax = q2(taxable * tp / Decimal(100))
    due = q2(taxable + tax)
    return {
        'invoice_no': data['invoice_no'],
        'seller': data['seller'],
        'customer': data['customer'],
        'lines': out_lines,
        'subtotal': float(subtotal),
        'discount': float(discount),
        'tax': float(tax),
        'amount_due': float(due),
    }


def main():
    try:
        ap = argparse.ArgumentParser()
        ap.add_argument('--input', required=True)
        args = ap.parse_args()
        with open(args.input, 'r', encoding='utf-8', errors='replace') as f:
            text = f.read()
        res = build(parse(text))
        print(json.dumps(res))
        return 0
    except Fix as e:
        print('FIX: %s' % e)
        return 1
    except BaseException as e:
        print('FIX: could not process the reply (%s); output one JSON object with invoice_no, seller, customer, items_text' % type(e).__name__)
        return 1


if __name__ == '__main__':
    code = main()
    sys.stdout.flush()
    sys.exit(code)
