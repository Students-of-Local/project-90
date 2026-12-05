from __future__ import annotations

from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    start_odo = float(facts["start_odometer_miles"])
    end_odo = float(facts["end_odometer_miles"])
    total_miles = round(end_odo - start_odo, 1)

    driving_hrs = float(facts["driving_hours"])
    duty_hrs = round(driving_hrs + float(facts["on_duty_not_driving_hours"]), 1)

    max_driving = float(facts["max_allowed_driving_hours"])
    max_duty = float(facts["max_allowed_duty_hours"])

    hos_status = "compliant"
    if driving_hrs > max_driving or duty_hrs > max_duty:
        hos_status = "violation"

    cargo_items = facts.get("cargo_items", [])
    total_cargo_weight = sum(int(item["weight_lbs"]) for item in cargo_items)
    total_gross_weight = int(facts["vehicle_empty_weight_lbs"]) + total_cargo_weight
    gvwr = int(facts["gross_vehicle_weight_rating_lbs"])

    weight_status = "within_limit"
    if total_gross_weight > gvwr:
        weight_status = "overweight"

    has_hazmat = any(item.get("is_hazardous") == "yes" for item in cargo_items)
    placard = facts.get("hazmat_placard_displayed") == "yes"
    papers = facts.get("shipping_papers_attached") == "yes"

    hazmat_status = "compliant"
    if has_hazmat:
        if not (placard and papers):
            hazmat_status = "violation"

    total_billed = 0.0
    for item in cargo_items:
        total_billed += float(item["freight_charge"]) + float(item["fuel_surcharge"]) + float(item["handling_fee"])
    total_billed = round(total_billed, 2)

    billed_stmt_total = round(float(facts["statement_billed_total"]), 2)
    billing_accuracy = "correct"
    if abs(total_billed - billed_stmt_total) > 0.01:
        billing_accuracy = "discrepancy"

    overall = "approved"
    if (
        hos_status != "compliant"
        or weight_status != "within_limit"
        or hazmat_status != "compliant"
        or billing_accuracy != "correct"
    ):
        overall = "flagged"

    return {
        "log_id": str(facts["log_id"]),
        "driver_name": str(facts["driver_name"]),
        "vehicle_id": str(facts["vehicle_id"]),
        "log_date": str(facts["log_date"]),
        "total_miles_driven": total_miles,
        "total_on_duty_hours": duty_hrs,
        "total_driving_hours": driving_hrs,
        "hours_of_service_status": hos_status,
        "total_cargo_weight_lbs": total_cargo_weight,
        "vehicle_weight_status": weight_status,
        "hazardous_materials_status": hazmat_status,
        "total_billed_amount": total_billed,
        "billing_accuracy_status": billing_accuracy,
        "overall_compliance": overall,
    }
