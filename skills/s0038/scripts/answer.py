from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

SUM_KEYS = ['gross_pay', 'net_pay', 'federal_income_tax', 'social_security_tax',
            'medicare_tax', 'state_income_tax', 'retirement_401k', 'health_premium',
            'union_dues', 'garnishment']


def _d(x):
    return Decimal(str(x))


def _r2(x):
    return x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def _f(x):
    return float(_r2(x))


def _bracket(table, wages, status):
    chosen = None
    for row in table:
        if _d(row['at_least']) <= wages:
            chosen = row
            if wages < _d(row['less_than']):
                break
    if chosen is None:
        chosen = table[0]
    return _d(chosen[status])


def answer(facts):
    ss_rate = _d(facts['social_security_rate']) / 100
    med_rate = _d(facts['medicare_rate']) / 100
    state_rate = _d(facts['state_tax_rate']) / 100
    base = _d(facts['social_security_wage_base'])
    table = facts['wage_table']
    zero = Decimal(0)
    sums = {k: zero for k in SUM_KEYS}
    rows = []
    for e in facts['employees']:
        gross = _r2(_d(e['gross_pay']))
        ret = _r2(gross * _d(e['retirement_percent']) / 100)
        health = _r2(_d(e['health_premium']))
        fed_w = max(gross - ret - health, zero)
        fica = max(gross - health, zero)
        fed = _r2(_bracket(table, fed_w, e['filing_status']))
        room = max(base - _d(e['ytd_social_security_wages']), zero)
        ss_w = min(fica, room)
        ss = _r2(ss_w * ss_rate)
        if ss_w <= 0:
            status = 'none'
        elif ss_w < fica:
            status = 'partial'
        else:
            status = 'full'
        med = _r2(fica * med_rate)
        st = _r2(fed_w * state_rate)
        union = _r2(_d(e['union_dues']))
        garn = _r2(_d(e['garnishment']))
        total = ret + health + fed + ss + med + st + union + garn
        net = gross - total
        vals = {
            'gross_pay': gross, 'net_pay': net, 'federal_income_tax': fed,
            'social_security_tax': ss, 'medicare_tax': med, 'state_income_tax': st,
            'retirement_401k': ret, 'health_premium': health, 'union_dues': union,
            'garnishment': garn,
        }
        for k in SUM_KEYS:
            sums[k] += vals[k]
        rows.append({
            'name': e['name'],
            'ss_status': status,
            'gross_pay': _f(gross),
            'retirement_401k': _f(ret),
            'health_premium': _f(health),
            'fed_taxable_wages': _f(fed_w),
            'fica_wages': _f(fica),
            'federal_income_tax': _f(fed),
            'social_security_tax': _f(ss),
            'medicare_tax': _f(med),
            'state_income_tax': _f(st),
            'union_dues': _f(union),
            'garnishment': _f(garn),
            'total_deductions': _f(total),
            'net_pay': _f(net),
        })
    totals = {k: _f(sums[k]) for k in SUM_KEYS}
    totals['employer_social_security'] = _f(sums['social_security_tax'])
    totals['employer_medicare'] = _f(sums['medicare_tax'])
    totals['federal_deposit_due'] = _f(
        sums['federal_income_tax'] + 2 * (sums['social_security_tax'] + sums['medicare_tax']))
    return {'company': facts['company'], 'employees': rows, 'totals': totals}
