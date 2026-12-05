from __future__ import annotations
from typing import Any


def answer(facts: dict[str, Any]) -> dict[str, Any]:
    req_id = str(facts["request_id"])
    cust_name = str(facts["customer_name"])
    cust_type = str(facts["customer_type"])
    deliv_method = str(facts["delivery_method"])
    req_basin = str(facts["requested_basin"])
    req_params = set(facts.get("requested_parameter_codes", []))

    station_results = []
    matching_stations = 0
    total_delivered = 0

    for st in facts.get("stations", []):
        st_id = str(st["station_id"])
        st_name = str(st["station_name"])
        basin = str(st.get("basin_name", ""))
        matches_basin = "yes" if basin == req_basin else "no"
        st_status = str(st.get("station_status", "active"))

        avail_params = []
        station_has_matching_requested = False

        for p in st.get("parameters", []):
            p_code = str(p["parameter_code"])
            p_name = str(p["parameter_name"])
            raw_count = int(p.get("record_count", 0))
            is_req = "yes" if p_code in req_params else "no"

            # If station matches basin and parameter is requested, include records
            if matches_basin == "yes" and is_req == "yes":
                delivered_count = raw_count
                if raw_count > 0:
                    station_has_matching_requested = True
                total_delivered += raw_count
            else:
                delivered_count = 0

            avail_params.append({
                "parameter_code": p_code,
                "parameter_name": p_name,
                "is_requested": is_req,
                "record_count": delivered_count,
            })

        if matches_basin == "yes" and station_has_matching_requested:
            matching_stations += 1

        station_results.append({
            "station_id": st_id,
            "station_name": st_name,
            "matches_basin": matches_basin,
            "available_parameters": avail_params,
            "station_status": st_status,
        })

    deliverable_status = "fulfilled" if matching_stations > 0 else "no_matching_data"

    return {
        "request_id": req_id,
        "customer_name": cust_name,
        "customer_type": cust_type,
        "delivery_method": deliv_method,
        "matching_stations_count": matching_stations,
        "deliverable_status": deliverable_status,
        "station_results": station_results,
        "total_records_delivered": total_delivered,
    }
