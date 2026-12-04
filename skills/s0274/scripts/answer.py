from fractions import Fraction


def _half_up(fr):
    # floor(fr + 1/2) for an exact Fraction
    n = fr.numerator
    d = fr.denominator
    return (2 * n + d) // (2 * d)


def answer(facts):
    lo = facts['valid_min']
    hi = facts['valid_max']
    miss = facts['missing_code']
    seen = set()
    recs = []
    for r in facts['records']:
        rid = r['record_id']
        raw = r['raw_value']
        adj = raw * 1000 if r['unit'] == 'thousands' else raw
        if rid in seen:
            st = 'duplicate'
        elif raw == miss:
            st = 'missing'
        elif adj < lo or adj > hi:
            st = 'out_of_range'
        else:
            st = 'keep'
        seen.add(rid)
        recs.append({
            'record_id': rid,
            'stratum': r['stratum'],
            'status': st,
            'adjusted_value': adj if st == 'keep' else 0,
        })
    strata = []
    grand = 0
    for s in facts['strata']:
        kept = [x for x in recs if x['stratum'] == s['name'] and x['status'] == 'keep']
        n = len(kept)
        total = sum(x['adjusted_value'] for x in kept)
        pop = s['population']
        if n == 0:
            weight = 0.0
            wt = 0
        else:
            weight = _half_up(Fraction(pop * 100, n)) / 100.0
            wt = _half_up(Fraction(pop * total, n))
        grand += wt
        strata.append({
            'stratum': s['name'],
            'kept_n': n,
            'weight': weight,
            'weighted_total': wt,
        })
    return {
        'records': recs,
        'strata': strata,
        'kept_total': sum(1 for x in recs if x['status'] == 'keep'),
        'weighted_grand_total': grand,
    }
