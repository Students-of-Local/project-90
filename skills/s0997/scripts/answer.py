from __future__ import annotations

import datetime as _dt


def _add_months(d: _dt.date, months: int) -> _dt.date:
    y = d.year + (d.month - 1 + months) // 12
    m = (d.month - 1 + months) % 12 + 1
    import calendar
    last = calendar.monthrange(y, m)[1]
    return _dt.date(y, m, min(d.day, last))


def answer(facts: dict) -> dict:
    order = _dt.date.fromisoformat(facts["order_date"])
    delivery = order + _dt.timedelta(days=int(facts["lead_time_days"]))
    warranty_end = _add_months(delivery, int(facts["warranty_months"]))
    sc_months = int(facts["service_contract_months"])
    if facts["service_contract"] == "none" or sc_months == 0:
        sc_end = delivery.isoformat()
    else:
        sc_end = _add_months(delivery, sc_months).isoformat()
    return {
        "customer_name": facts["customer_name"],
        "product_name": facts["product_name"],
        "estimated_delivery_date": delivery.isoformat(),
        "delivery_status": facts["delivery_status"],
        "warranty_end_date": warranty_end.isoformat(),
        "warranty_months": int(facts["warranty_months"]),
        "service_contract": facts["service_contract"],
        "service_contract_end_date": sc_end,
    }
