from __future__ import annotations

import calendar
import datetime
from typing import Any


def _add_months(source_date: datetime.date, months: int) -> datetime.date:
    """Add calendar months to a date, preserving day or pinning to month end."""
    month = source_date.month - 1 + months
    year = source_date.year + month // 12
    month = month % 12 + 1
    day = min(source_date.day, calendar.monthrange(year, month)[1])
    return datetime.date(year, month, day)


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    disp_date = datetime.date.fromisoformat(facts["dispatch_date"])
    transit = int(facts["transit_days"])
    delivery_date = disp_date + datetime.timedelta(days=transit)

    # Service dates
    srv_months = int(facts["service_duration_months"])
    if facts["service_tier"] == "none" or srv_months == 0:
        srv_start = delivery_date
        srv_end = delivery_date
    else:
        srv_start = delivery_date
        srv_end = _add_months(delivery_date, srv_months)

    # Warranty dates
    w_months = int(facts["warranty_months"])
    warranty_exp = _add_months(delivery_date, w_months)

    return {
        "order_id": facts["order_id"],
        "customer_name": facts["customer_name"],
        "customer_contact_email": facts["customer_contact_email"],
        "estimated_delivery_date": delivery_date.isoformat(),
        "delivery_status": facts["delivery_status_cue"],
        "shipping_carrier": facts["shipping_carrier"],
        "tracking_reference": facts["tracking_reference"],
        "service_contract": {
            "contract_tier": facts["service_tier"],
            "response_time_hours": int(facts["service_sla_hours"]),
            "service_start_date": srv_start.isoformat(),
            "service_end_date": srv_end.isoformat(),
        },
        "warranty": {
            "warranty_type": facts["warranty_type"],
            "coverage_months": w_months,
            "warranty_expiration_date": warranty_exp.isoformat(),
        },
        "regulatory_compliance": {
            "certification": facts["compliance_cert"],
            "hazmat_classification": facts["hazmat_class"],
        },
        "notification_channel": facts["comm_channel"],
        "communication_status": "notice_prepared",
    }
