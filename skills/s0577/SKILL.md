---
name: s0577
description: Process customer hydrologic information requests by matching requested parameters against hydrologic station catalog data and preparing fulfillment packages.
---

# Hydrologic Data Request Fulfillment (Project 90, <= 3B Tier)

Locate and deliver requested hydrologic information for contractors, government agencies, or the public.

## Output Format

Emit a single JSON object. No Markdown code fences (no ```), no leading or trailing commentary.

```json
{
  "request_id": "REQ-2026-001",
  "customer_name": "Apex Engineering",
  "customer_type": "contractor",
  "delivery_method": "email_attachment",
  "matching_stations_count": 1,
  "deliverable_status": "fulfilled",
  "station_results": [
    {
      "station_id": "USGS-01646500",
      "station_name": "Potomac River at Point of Rocks",
      "matches_basin": "yes",
      "available_parameters": [
        {
          "parameter_code": "00060",
          "parameter_name": "Discharge (cfs)",
          "is_requested": "yes",
          "record_count": 365
        }
      ],
      "station_status": "active"
    }
  ],
  "total_records_delivered": 365
}
```

## Rules and Steps

1. Copy `request_id`, `customer_name`, `customer_type`, and `delivery_method` exactly character-for-character from the input.
2. For each station in `stations` in input order:
   - Copy `station_id` and `station_name` character-for-character.
   - Determine `matches_basin`: "yes" if station's `basin_name` equals the request's `requested_basin`, else "no".
   - For each parameter in `station.parameters` in input order:
     - Copy `parameter_code` and `parameter_name` character-for-character.
     - Determine `is_requested`: "yes" if `parameter_code` is in `requested_parameter_codes`, else "no".
     - Set `record_count`: if `is_requested` is "yes" and `matches_basin` is "yes", copy `record_count`; if `is_requested` is "no" or `matches_basin` is "no", set `record_count` to 0.
   - Copy `station_status` ("active" or "inactive").
3. Calculate `matching_stations_count`:
   - Count of stations where `matches_basin` is "yes" AND at least one parameter has `is_requested` == "yes" and `record_count` > 0.
4. Calculate `total_records_delivered`:
   - Sum of `record_count` across all parameters for all stations where `matches_basin` is "yes".
5. Set `deliverable_status`:
   - "fulfilled" if `matching_stations_count` > 0.
   - "no_matching_data" if `matching_stations_count` == 0.

## Traps
- Do not wrap in ```json ``` markdown fences.
- Maintain exact list order matching the input stations and parameters.
- Respect case-sensitive matching for basin names.

## Example
EXAMPLE ONLY (do not copy any name, ID, or number from this example into your answer)
Input:
Request REQ-9999 from "Metro Transit Authority" (government_entity). Delivery via secure_portal. Requested basin "Blue River Basin". Requested parameter codes: ["00065"].
Station ST-101 ("Blue River Gaging Station"), basin "Blue River Basin", status active. Parameters: [{"parameter_code": "00065", "parameter_name": "Gage height (ft)", "record_count": 120}].
Output:
{"request_id": "REQ-9999", "customer_name": "Metro Transit Authority", "customer_type": "government_entity", "delivery_method": "secure_portal", "matching_stations_count": 1, "deliverable_status": "fulfilled", "station_results": [{"station_id": "ST-101", "station_name": "Blue River Gaging Station", "matches_basin": "yes", "available_parameters": [{"parameter_code": "00065", "parameter_name": "Gage height (ft)", "is_requested": "yes", "record_count": 120}], "station_status": "active"}], "total_records_delivered": 120}
