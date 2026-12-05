"""Answer key for s0882: issue a fishing license, small game license or deer permit."""
import datetime
from decimal import Decimal

# cents: (resident, nonresident)
FEES = {
    'fishing': {'annual': (2500, 5500), 'three_day': (1150, 1850)},
    'small_game': {'annual': (2000, 8500), 'three_day': (900, 3000)},
    'deer_permit': {'annual': (3500, 21000), 'three_day': (1750, 7500)},
}
ISSUING_CHARGE = 200


def _cents(value):
    return int((Decimal(str(value)) * 100).to_integral_value())


def answer(facts):
    kind = facts['license_kind']
    term = facts['term']
    age = facts['age_years']
    resident = facts['residence_months'] >= 6
    base = FEES[kind][term][0 if resident else 1]
    if resident and age >= 65:
        base //= 2
    total = base + ISSUING_CHARGE
    tendered = _cents(facts['amount_tendered'])
    hunting = kind != 'fishing'

    if facts['revocation_status'] == 'revoked':
        decision = 'deny_revoked'
    elif (not hunting) and age < 16:
        decision = 'not_required'
    elif hunting and age < 12:
        decision = 'deny_age'
    elif hunting and age < 40 and facts['hunter_ed_card'] == 'no':
        decision = 'deny_hunter_ed'
    elif tendered < total:
        decision = 'hold_short_payment'
    else:
        decision = 'issue'

    fee_due = total if decision in ('issue', 'hold_short_payment') else 0
    change_due = tendered - total if decision == 'issue' else tendered

    d = datetime.date.fromisoformat(facts['application_date'])
    if term == 'annual':
        exp = datetime.date(d.year, 12, 31)
    else:
        exp = d + datetime.timedelta(days=2)

    return {
        'holder_name': facts['applicant_name'],
        'document_number': facts['form_serial'],
        'document_type': ('resident_' if resident else 'nonresident_') + kind,
        'decision': decision,
        'fee_due': round(fee_due / 100, 2),
        'change_due': round(change_due / 100, 2),
        'expiration_date': exp.isoformat(),
    }
