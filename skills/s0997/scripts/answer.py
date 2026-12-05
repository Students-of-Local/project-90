from __future__ import annotations

import calendar
import datetime as _dt


def _add_months(start: str, months: int) -> str:
    d = _dt.date.fromisoformat(start)
    total = d.month - 1 + months
    year = d.year + total // 12
    month = total % 12 + 1
    last = calendar.monthrange(year, month)[1]
    day = min(d.day, last)
    end = _dt.date(year, month, day) - _dt.timedelta(days=1)
    return end.isoformat()


def answer(facts: dict) -> dict:
    order = _dt.date.fromisoformat(facts["order_date"])
    delivery = order + _dt.timedelta(days=int(facts["lead_time_days"]))
    contract_end = _add_months(facts["service_contract_start"], int(facts["service_contract_months"]))
    warranty_end = _add_months(facts["warranty_start"], int(facts["warranty_months"]))
    as_of = _dt.date.fromisoformat(facts["as_of_date"])
    status = "active" if as_of <= _dt.date.fromisoformat(warranty_end) else "expired"
    return {
        "customer_name": facts["customer_name"],
        "product_name": facts["product_name"],
        "estimated_delivery_date": delivery.isoformat(),
        "service_contract_end_date": contract_end,
        "warranty_end_date": warranty_end,
        "warranty_status": status,
    }
