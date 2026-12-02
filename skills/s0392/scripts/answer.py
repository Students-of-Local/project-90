"""Answer key for s0392: concrete element takeoff from blueprint facts."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _r2(x: Decimal) -> float:
    return float(x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def answer(facts):
    length = Decimal(str(facts['length_ft']))
    width = Decimal(str(facts['width_ft']))
    thick = Decimal(str(facts['thickness_in']))
    count = int(facts['count'])
    cuft = length * width * thick / Decimal(12) * Decimal(count)
    cuyd = cuft / Decimal(27)
    return {
        'mark': facts['mark'],
        'element': facts['element'],
        'length_ft': facts['length_ft'],
        'width_ft': facts['width_ft'],
        'thickness_in': facts['thickness_in'],
        'count': count,
        'concrete_psi': facts['concrete_psi'],
        'rebar': facts['rebar'],
        'volume_cuft': _r2(cuft),
        'volume_cuyd': _r2(cuyd),
    }
