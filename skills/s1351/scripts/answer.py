from __future__ import annotations


def answer(facts):
    day = facts["availability"]["technician_day"]
    return {
        "customer_name": facts["customer"]["name"],
        "service_type": facts["request"]["service_type"],
        "scheduled_day": day,
        "scheduled_hour": facts["availability"]["technician_slot_hour"],
        "work_order_status": "opened",
        "house_requisition_count": facts["parts"]["house_stock_count"],
        "stock_order_count": facts["parts"]["order_needed_count"],
    }
