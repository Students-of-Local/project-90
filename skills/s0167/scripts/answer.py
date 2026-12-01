from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP


def _r2(x: Decimal) -> float:
    return float(x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def answer(facts: dict) -> dict:
    value = Decimal(str(facts['declared_value']))
    duty = value * Decimal(str(facts['duty_rate_percent'])) / Decimal('100')
    tariff = value * Decimal(str(facts['tariff_rate_percent'])) / Decimal('100')
    duty_r = _r2(duty)
    tariff_r = _r2(tariff)
    total = _r2(Decimal(str(duty_r)) + Decimal(str(tariff_r)))
    return {
        'shipment_id': facts['shipment_id'],
        'currency': 'USD',
        'assessed_value': _r2(value),
        'duty_amount': duty_r,
        'tariff_amount': tariff_r,
        'total_payment': total,
    }
