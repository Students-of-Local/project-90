from decimal import Decimal, ROUND_HALF_UP


def _d(x):
    return Decimal(str(x))


def _r(d):
    return d.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def answer(facts):
    f = facts
    rate = _d(f['hourly_rate'])
    gross = _r(_d(f['regular_hours']) * rate + _d(f['overtime_hours']) * rate * Decimal('1.5'))
    ret = _r(gross * _d(f['retirement_percent']) / 100)
    health = _r(_d(f['health_premium']))
    fed_wages = gross - ret - health
    fica = gross - health
    allow = _d(f['allowance_single'] if f['filing_status'] == 'single' else f['allowance_married'])
    excess = max(Decimal(0), fed_wages - allow)
    limit = _d(f['bracket_limit'])
    low = min(excess, limit)
    high = max(Decimal(0), excess - limit)
    fed = _r(low * _d(f['rate_low_percent']) / 100 + high * _d(f['rate_high_percent']) / 100)
    room = max(Decimal(0), _d(f['ss_wage_base']) - _d(f['ytd_ss_wages']))
    if fica <= room:
        status = 'full'
        taxed = fica
    elif room > 0:
        status = 'partial'
        taxed = room
    else:
        status = 'capped'
        taxed = Decimal(0)
    ss = _r(taxed * _d(f['ss_rate_percent']) / 100)
    med = _r(fica * _d(f['medicare_rate_percent']) / 100)
    post = _r(_d(f['union_dues']) + _d(f['garnishment']))
    total = ret + health + fed + ss + med + post
    net = gross - total
    deposit = fed + 2 * (ss + med)
    return {
        'employee': f['employee'],
        'gross_pay': float(gross),
        'retirement_deduction': float(ret),
        'health_deduction': float(health),
        'fed_taxable_wages': float(fed_wages),
        'fica_wages': float(fica),
        'federal_tax': float(fed),
        'ss_status': status,
        'social_security': float(ss),
        'medicare': float(med),
        'post_tax_deductions': float(post),
        'total_deductions': float(total),
        'net_pay': float(net),
        'tax_deposit_due': float(deposit),
    }
