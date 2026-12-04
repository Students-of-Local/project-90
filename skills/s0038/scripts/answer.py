"""Answer key for s0038: payroll deductions, net pay and payroll totals."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def _r2(x):
    return x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def _f(x):
    return float(x)


def answer(facts):
    hundred = Decimal(100)
    ss_rate = _d(facts['ss_rate_percent'])
    med_rate = _d(facts['medicare_rate_percent'])
    state_rate = _d(facts['state_rate_percent'])
    base = _d(facts['ss_wage_base'])
    table = facts['withholding_table']
    zero = Decimal(0)

    emps = []
    sums = {k: zero for k in ['gross', 'ded', 'net', 'fica', 'fed', 'state', 'ret', 'garn', 'health']}
    for e in facts['employees']:
        gross = _d(e['gross_pay'])
        retirement = _r2(gross * _d(e['retirement_percent']) / hundred)
        health = _d(e['health_premium'])
        fit_wages = max(zero, gross - retirement - health)
        fica_wages = gross - health
        room = max(zero, base - _d(e['ytd_ss_wages']))
        ss_wages = max(zero, min(fica_wages, room))
        ss = _r2(ss_wages * ss_rate / hundred)
        med = _r2(fica_wages * med_rate / hundred)
        rows = [t for t in table if t['filing_status'] == e['filing_status'] and _d(t['over']) <= fit_wages]
        if rows:
            row = max(rows, key=lambda t: _d(t['over']))
            fed = _r2(_d(row['base_tax']) + _d(row['rate_percent']) * (fit_wages - _d(row['over'])) / hundred)
        else:
            fed = zero
        state = _r2(fit_wages * state_rate / hundred)
        garn = _d(e['garnishment'])
        total = retirement + health + fed + ss + med + state + garn
        net = gross - total
        capped = 'capped' if ss_wages < fica_wages else 'not_capped'
        emps.append({
            'name': e['name'],
            'gross_pay': _f(gross),
            'retirement': _f(retirement),
            'health_premium': _f(health),
            'fit_wages': _f(fit_wages),
            'ss_wages': _f(ss_wages),
            'federal_tax': _f(fed),
            'social_security': _f(ss),
            'medicare': _f(med),
            'state_tax': _f(state),
            'garnishment': _f(garn),
            'total_deductions': _f(total),
            'net_pay': _f(net),
            'ss_limit': capped,
        })
        sums['gross'] += gross
        sums['ded'] += total
        sums['net'] += net
        sums['fica'] += ss + med
        sums['fed'] += fed
        sums['state'] += state
        sums['ret'] += retirement
        sums['garn'] += garn
        sums['health'] += health

    return {
        'company': facts['company'],
        'employees': emps,
        'totals': {
            'total_gross': _f(sums['gross']),
            'total_deductions': _f(sums['ded']),
            'total_net_pay': _f(sums['net']),
            'employer_fica': _f(sums['fica']),
            'federal_deposit': _f(sums['fed'] + sums['fica'] * 2),
            'state_tax_payable': _f(sums['state']),
            'retirement_payable': _f(sums['ret']),
            'garnishments_payable': _f(sums['garn']),
            'health_premiums_payable': _f(sums['health']),
        },
    }
