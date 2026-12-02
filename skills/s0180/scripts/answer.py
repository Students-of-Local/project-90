def answer(facts):
    units = facts["units_shipped"]
    complaints = facts["complaints"]
    rate = round(complaints / units * 1000, 2)
    on_time = round(facts["inspections_on_time"] / facts["inspections_total"] * 100, 1)
    dev = facts["deviations"]
    return {"metrics": [
        {"metric_name": "complaint_rate", "value": rate,
         "status": "meets_target" if rate <= facts["complaint_target_per_1000"] else "below_target"},
        {"metric_name": "on_time_inspection_percent", "value": on_time,
         "status": "meets_target" if on_time >= facts["on_time_target_percent"] else "below_target"},
        {"metric_name": "deviation_count", "value": dev,
         "status": "meets_target" if dev <= facts["deviation_target"] else "below_target"},
    ]}
